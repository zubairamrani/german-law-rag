from django.db import models
from pgvector.django import HnswIndex, VectorField

from .embeddings import EMBEDDING_DIM


class Law(models.Model):
    """One law as downloaded from gesetze-im-internet.de, kept raw for chunking later."""

    slug = models.CharField(max_length=50, unique=True)  # URL part, e.g. "bgb"
    abbreviation = models.CharField(max_length=50)  # <amtabk> (fallback <jurabk>), e.g. "BGB"
    title = models.TextField()  # <langue>, e.g. "Bürgerliches Gesetzbuch"
    source_url = models.URLField()
    raw_xml = models.TextField()
    fetched_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.abbreviation


class Chunk(models.Model):
    """One retrievable piece of a law: a whole § or, for long ones, a single Absatz."""

    law = models.ForeignKey(Law, on_delete=models.CASCADE, related_name="chunks")
    section = models.CharField(max_length=64)  # <enbez>, e.g. "§ 626" or "Art 1"
    title = models.CharField(max_length=255, blank=True)  # <titel>, missing on some norms
    absatz = models.CharField(max_length=10, blank=True)  # e.g. "2" or "1a"; empty = whole §
    content = models.TextField()
    pos = models.PositiveIntegerField()  # order within the law
    embedding = VectorField(dimensions=EMBEDDING_DIM, null=True)  # null until embed_chunks ran

    class Meta:
        ordering = ["law", "pos"]
        constraints = [
            models.UniqueConstraint(fields=["law", "pos"], name="unique_chunk_pos_per_law"),
        ]
        indexes = [
            # Approximate nearest-neighbour index; opclass must match the query operator
            # (vector_cosine_ops <-> CosineDistance / <=>), else Postgres ignores it.
            HnswIndex(
                name="chunk_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self):
        absatz = f" Abs. {self.absatz}" if self.absatz else ""
        return f"{self.section}{absatz} {self.law}"
