from django.conf import settings
from django.db import models
from pgvector.django import HnswIndex, VectorField

from .embeddings import EMBEDDING_DIM


class Matter(models.Model):
    """A client case ("Mandat"). Its documents are visible only to its members (ethical wall)."""

    name = models.CharField(max_length=200, unique=True)
    client = models.CharField(max_length=200)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="matters", blank=True)

    def __str__(self):
        return self.name


class Law(models.Model):
    """A source document: a public law from gesetze-im-internet.de (raw XML kept for chunking),
    or a client document that belongs to a matter."""

    slug = models.CharField(max_length=50, unique=True)  # URL part, e.g. "bgb"
    abbreviation = models.CharField(max_length=50)  # <amtabk> (fallback <jurabk>), e.g. "BGB"
    title = models.TextField()  # <langue>, e.g. "Bürgerliches Gesetzbuch"
    source_url = models.URLField(blank=True)
    raw_xml = models.TextField(blank=True)  # empty for client documents
    # null = public law, visible to everyone. Source of truth for access; copied to each Chunk.
    matter = models.ForeignKey(Matter, null=True, blank=True, on_delete=models.CASCADE, related_name="documents")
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
    # Copy of law.matter, so retrieval filters on one indexed column without a join
    # (like metadata filters in a vector DB). Set wherever chunks are created.
    matter = models.ForeignKey(Matter, null=True, blank=True, on_delete=models.CASCADE, related_name="chunks")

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
