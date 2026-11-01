from django.core.management.base import BaseCommand

from laws.search import vector_search


class Command(BaseCommand):
    help = "Print the top-k chunks for a question (vector search)."

    def add_arguments(self, parser):
        parser.add_argument("question")
        parser.add_argument("-k", type=int, default=5)
        parser.add_argument("--explain", action="store_true", help="Show the Postgres query plan.")

    def handle(self, *args, question, k, explain, **options):
        results = vector_search(question, k)
        if explain:
            self.stdout.write(results.explain(analyze=True))
            return
        for rank, chunk in enumerate(results, 1):
            absatz = f" Abs. {chunk.absatz}" if chunk.absatz else ""
            preview = chunk.content[:150].replace("\n", " ")
            self.stdout.write(
                f"{rank}. [{chunk.distance:.3f}] {chunk.law.abbreviation} {chunk.section}{absatz} {chunk.title}\n"
                f"   {preview}"
            )
