from django.core.management.base import BaseCommand

from laws.answer import answer, build_messages
from laws.search import hybrid_search


class Command(BaseCommand):
    help = "Answer a question from the laws (hybrid search + LLM), with cited sources."

    def add_arguments(self, parser):
        parser.add_argument("question")
        parser.add_argument("-k", type=int, default=5, help="Number of chunks sent to the LLM.")
        parser.add_argument("--think", action="store_true", help="Let the model reason first (slow).")
        parser.add_argument("--show-prompt", action="store_true", help="Print the prompt, don't call the LLM.")

    def handle(self, *args, question, k, think, show_prompt, **options):
        if show_prompt:
            for message in build_messages(question, hybrid_search(question, k)):
                self.stdout.write(f"===== {message['role']}\n{message['content']}\n")
            return

        result = answer(question, k, think)
        self.stdout.write(result.text + "\n")
        self.stdout.write("Quellen:")
        for i, chunk in enumerate(result.sources, 1):
            marker = "*" if chunk in result.cited else " "
            self.stdout.write(f" {marker}[{i}] {chunk} — {chunk.title}")
        self.stdout.write("(* = in der Antwort zitiert)")
