from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from laws.search import hybrid_search, keyword_search, reranked_search, vector_search

SEARCHES = {"vector": vector_search, "keyword": keyword_search, "hybrid": hybrid_search, "rerank": reranked_search}
# The attribute each search annotates its score on.
SCORE_ATTR = {"vector": "distance", "keyword": "rank", "hybrid": "rrf_score", "rerank": "rerank_score"}


class Command(BaseCommand):
    help = "Print the top-k chunks for a question."

    def add_arguments(self, parser):
        parser.add_argument("question")
        parser.add_argument("-k", type=int, default=5)
        parser.add_argument("--mode", choices=SEARCHES, default="vector")
        parser.add_argument("--explain", action="store_true", help="Show the Postgres query plan.")
        parser.add_argument("--user", help="Search as this user (sees their matters' documents); default: public laws only.")

    def handle(self, *args, question, k, mode, explain, user: str | None = None, **options):
        username = user
        user = get_user_model().objects.get(username=username) if username else None
        results = SEARCHES[mode](question, k, user)
        if explain:
            self.stdout.write(results.explain(analyze=True))
            return
        for rank, chunk in enumerate(results, 1):
            absatz = f" Abs. {chunk.absatz}" if chunk.absatz else ""
            preview = chunk.content[:150].replace("\n", " ")
            score = getattr(chunk, SCORE_ATTR[mode])
            self.stdout.write(
                f"{rank}. [{score:.3f}] {chunk.law.abbreviation} {chunk.section}{absatz} {chunk.title}\n"
                f"   {preview}"
            )
