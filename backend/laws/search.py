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
