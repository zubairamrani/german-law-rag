"""Everything that must be identical when embedding chunks (step 4) and questions (step 5)."""

from functools import cache

EMBEDDING_MODEL = "BAAI/bge-m3"
EMBEDDING_DIM = 1024  # must match Chunk.embedding


@cache
def get_model():
    # Imported lazily: loading torch takes seconds, and most manage.py commands don't need it.
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL)


def chunk_text(chunk):
    """The text we embed for a chunk: a citation header plus the legal text.

    The header gives Absatz chunks the context they lack on their own
    ("(2) Die Kündigung kann nur ..." doesn't say which § it belongs to).
    bge-m3 needs no "query:"/"passage:" prefix.
    """
    absatz = f" Abs. {chunk.absatz}" if chunk.absatz else ""
    header = f"{chunk.law.abbreviation} {chunk.section}{absatz} {chunk.title}".strip()
    return f"{header}\n{chunk.content}"


def embed(texts, **kwargs):
    """Normalized embeddings, so cosine similarity == dot product."""
    return get_model().encode(texts, normalize_embeddings=True, **kwargs)
