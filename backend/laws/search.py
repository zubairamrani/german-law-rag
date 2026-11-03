import re
from functools import cache

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Q
from pgvector.django import CosineDistance

from .embeddings import chunk_text, embed
from .models import Chunk


def visible_chunks(user=None):
    """Chunks this user may retrieve: public laws plus their matters' documents.

    The access filter for EVERY retrieval path. It's applied in SQL (WHERE), before ranking, so
    a forbidden chunk never reaches ranking, the reranker, the prompt or the answer. Deny by
    default: no user (or an anonymous one) sees public laws only.
    """
    allowed = Q(matter__isnull=True)
    if user is not None and user.is_authenticated:
        # IDs first instead of a join through the membership table: simpler, duplicate-free SQL.
        allowed |= Q(matter__in=list(user.matters.values_list("id", flat=True)))
    return Chunk.objects.select_related("law", "matter").filter(allowed)


def vector_search(question, k=5, user=None):
    """The k chunks whose embeddings are closest to the question's (smallest cosine distance)."""
    query_vector = embed([question])[0]
    return (
        visible_chunks(user)
        .exclude(embedding=None)
        .annotate(distance=CosineDistance("embedding", query_vector))
        .order_by("distance")[:k]
    )


# "german" stems words (Kündigung/kündigen -> kundig) and drops stopwords (der, ein, ...).
TS_CONFIG = "german"
# How many candidates each search contributes to the hybrid merge.
CANDIDATES = 50
# RRF damping constant from the original paper; keeps rank 1 from dominating.
RRF_K = 60
# Cross-encoder from the same family as bge-m3 (multilingual, German works).
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
# How many hybrid results the reranker re-scores. More = better recall, slower (CPU).
RERANK_CANDIDATES = 30


def keyword_search(question, k=5, user=None):
    """The k chunks that best match the question's words (Postgres full-text search).

    Returns chunks annotated with `rank` (higher = better), best first.
    """
    # OR the words: websearch_to_tsquery would AND them, and a natural question
    # ("Wann kann ...") rarely has every word in one chunk. Ranking rewards chunks
    # that match more of them.
    words = re.findall(r"\w+", question)
    query = SearchQuery(" or ".join(words), config=TS_CONFIG, search_type="websearch")
    # Weights: a hit in "BGB § 626" (A) beats one in the title (B) beats one in the text (D).
    # No length normalization: it pushed long § like 626 below short ones that only match "BGB".
    # cover_density (ts_rank_cd) also rewards query words that appear close together.
    vector = (
        SearchVector("law__abbreviation", "section", config=TS_CONFIG, weight="A")
        + SearchVector("title", config=TS_CONFIG, weight="B")
        + SearchVector("content", config=TS_CONFIG, weight="D")
    )
    return (
        visible_chunks(user)
        .annotate(search=vector, rank=SearchRank(vector, query, cover_density=True))
        .filter(search=query)
        .order_by("-rank")[:k]
    )


def hybrid_search(question, k=5, user=None):
    """Vector + keyword results merged with Reciprocal Rank Fusion (RRF).

    Returns a list of chunks with an `rrf_score` attribute (higher = better), best first.
    """
    # Distances and ts_rank live on different scales, so RRF ignores scores and
    # uses only positions: score = sum of 1 / (RRF_K + rank) over both lists.
    chunks, scores = {}, {}
    # Both legs filter by user; hybrid and rerank only ever see what these return.
    for results in (vector_search(question, CANDIDATES, user), keyword_search(question, CANDIDATES, user)):
        for rank, chunk in enumerate(results, 1):
            chunks.setdefault(chunk.pk, chunk)
            scores[chunk.pk] = scores.get(chunk.pk, 0) + 1 / (RRF_K + rank)
    top = sorted(scores, key=scores.get, reverse=True)[:k]
    for pk in top:
        chunks[pk].rrf_score = scores[pk]
    return [chunks[pk] for pk in top]


@cache
def get_reranker():
    from sentence_transformers import CrossEncoder  # lazy: torch is slow to import

    # max_length 512 tokens covers the median chunk; still ~25 s for 30 candidates on CPU.
    return CrossEncoder(RERANK_MODEL, max_length=512)


def rerank(question, chunks, k=5):
    """A cross-encoder re-scores each (question, chunk) pair; returns the top k, best first.

    Sets `rerank_score` (0..1, higher = better). Unlike RRF or cosine distance, this score judges
    the pair directly, so it's comparable across questions (usable as an "is anything relevant?"
    threshold).
    """
    scores = get_reranker().predict([(question, chunk_text(chunk)) for chunk in chunks])
    for chunk, score in zip(chunks, scores):
        chunk.rerank_score = float(score)
    return sorted(chunks, key=lambda c: c.rerank_score, reverse=True)[:k]


def reranked_search(question, k=5, user=None):
    """Hybrid search for RERANK_CANDIDATES candidates, then rerank them down to k."""
    return rerank(question, hybrid_search(question, RERANK_CANDIDATES, user), k)
