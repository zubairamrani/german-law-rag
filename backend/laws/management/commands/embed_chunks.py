from django.core.management.base import BaseCommand

from laws.embeddings import EMBEDDING_MODEL, chunk_text, embed
from laws.models import Chunk

GROUP_SIZE = 256  # chunks encoded and saved together; a crash loses at most one group


class Command(BaseCommand):
    help = f"Embed chunks with {EMBEDDING_MODEL} and store the vectors in pgvector."

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", help="Laws to embed; all if omitted.")
        parser.add_argument("--all", action="store_true", help="Re-embed chunks that already have a vector.")
        parser.add_argument("--batch-size", type=int, default=16)

    def handle(self, *args, slugs, all, batch_size, **options):
        chunks = Chunk.objects.select_related("law")
        if slugs:
            chunks = chunks.filter(law__slug__in=slugs)
        if not all:
            chunks = chunks.filter(embedding__isnull=True)

        # Sort by length so each batch holds similar-length texts: less padding, much faster.
        chunks = sorted(chunks, key=lambda c: len(chunk_text(c)))
        self.stdout.write(f"Embedding {len(chunks)} chunks with {EMBEDDING_MODEL}")

        for start in range(0, len(chunks), GROUP_SIZE):
            group = chunks[start:start + GROUP_SIZE]
            vectors = embed([chunk_text(c) for c in group], batch_size=batch_size)
            for chunk, vector in zip(group, vectors):
                chunk.embedding = vector
            Chunk.objects.bulk_update(group, ["embedding"])
            self.stdout.write(f"  {start + len(group)}/{len(chunks)}")
