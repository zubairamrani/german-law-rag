import re

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from pgvector.django import CosineDistance

from .embeddings import embed
from .models import Chunk


def vector_search(question, k=5):
    """The k chunks whose embeddings are closest to the question's (smallest cosine distance)."""
    query_vector = embed([question])[0]
    return (
        Chunk.objects.select_related("law")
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


def keyword_search(question, k=5):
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
        Chunk.objects.select_related("law")
        .annotate(search=vector, rank=SearchRank(vector, query, cover_density=True))
        .filter(search=query)
        .order_by("-rank")[:k]
    )


def hybrid_search(question, k=5):
    """Vector + keyword results merged with Reciprocal Rank Fusion (RRF).

    Returns a list of chunks with an `rrf_score` attribute (higher = better), best first.
    """
    # Distances and ts_rank live on different scales, so RRF ignores scores and
    # uses only positions: score = sum of 1 / (RRF_K + rank) over both lists.
    chunks, scores = {}, {}
    for results in (vector_search(question, CANDIDATES), keyword_search(question, CANDIDATES)):
        for rank, chunk in enumerate(results, 1):
            chunks.setdefault(chunk.pk, chunk)
            scores[chunk.pk] = scores.get(chunk.pk, 0) + 1 / (RRF_K + rank)
    top = sorted(scores, key=scores.get, reverse=True)[:k]
    for pk in top:
        chunks[pk].rrf_score = scores[pk]
    return [chunks[pk] for pk in top]
