from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from laws.answer import answer, build_messages
from laws.search import reranked_search


class Command(BaseCommand):
    help = "Answer a question from the laws (hybrid search + LLM), with cited sources."

    def add_arguments(self, parser):
        parser.add_argument("question")
        parser.add_argument("-k", type=int, default=5, help="Number of chunks sent to the LLM.")
        parser.add_argument("--think", action="store_true", help="Let the model reason first (slow).")
        parser.add_argument("--show-prompt", action="store_true", help="Print the prompt, don't call the LLM.")
        parser.add_argument("--no-rerank", action="store_true", help="Skip the reranker (and its relevance gate).")
        parser.add_argument("--user", help="Search as this user (sees their matters' documents); default: public laws only.")

    def handle(self, *args, question, k, think, show_prompt, no_rerank, user: str | None = None, **options):
        username = user
        user = get_user_model().objects.get(username=username) if username else None
        if show_prompt:
            for message in build_messages(question, reranked_search(question, k, user)):
                self.stdout.write(f"===== {message['role']}\n{message['content']}\n")
            return

        result = answer(question, k, think, user, use_reranker=not no_rerank)
        self.stdout.write(result.text + "\n")
        self.stdout.write("Quellen:")
        for i, chunk in enumerate(result.sources, 1):
            marker = "*" if chunk in result.cited else " "
            score = f"{chunk.rerank_score:.3f}" if hasattr(chunk, "rerank_score") else "  -  "
            self.stdout.write(f" {marker}[{i}] {score} {chunk} — {chunk.title}")
        self.stdout.write("(* = in der Antwort zitiert, Zahl = Rerank-Score)")
        gate = {
            "none": "gestoppt vor dem LLM",
            "low": "LLM aufgerufen, unsichere Quellenlage",
            "high": "LLM aufgerufen",
            "unknown": "aus (ohne Reranker)",
        }[result.confidence]
        timings = ", ".join(f"{stage} {sec:.1f}s" for stage, sec in result.timings.items())
        self.stdout.write(f"Relevanz-Gate: {gate} | {timings}")
