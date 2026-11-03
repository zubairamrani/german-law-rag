import time

from django.core.management.base import BaseCommand

from laws.eval_questions import QUESTIONS
from laws.management.commands.search import SEARCHES

KS = (1, 3, 5)


def first_hit_rank(chunks, gold):
    """1-based rank of the first chunk whose (law, section) is in gold; None if not retrieved."""
    for rank, chunk in enumerate(chunks, 1):
        if (chunk.law.abbreviation, chunk.section) in gold:
            return rank
    return None


class Command(BaseCommand):
    help = "Measure retrieval quality (hit@k, MRR) on the test questions, per search mode."

    def add_arguments(self, parser):
        parser.add_argument("--modes", nargs="+", choices=SEARCHES, default=list(SEARCHES))

    def handle(self, *args, modes, **options):
        ranks = {}  # mode -> list of first-hit ranks (None = miss), one per question
        for mode in modes:
            start = time.time()
            ranks[mode] = [first_hit_rank(SEARCHES[mode](q, max(KS)), set(gold)) for q, gold in QUESTIONS]
            self.stderr.write(f"{mode}: {time.time() - start:.1f}s")

        # Per question: rank of the first correct § in each mode ("-" = not in top 5).
        self.stdout.write(" ".join(f"{m:>7}" for m in modes) + "  question")
        for i, (question, _) in enumerate(QUESTIONS):
            cells = " ".join(f"{ranks[m][i] or '-':>7}" for m in modes)
            self.stdout.write(f"{cells}  {question}")

        # Summary: hit@k = share of questions with a hit in the top k; MRR = mean of 1/rank.
        n = len(QUESTIONS)
        self.stdout.write(f"\n{'mode':<8}" + "".join(f"{f'hit@{k}':>8}" for k in KS) + f"{'MRR':>8}")
        for m in modes:
            hits = "".join(f"{sum(1 for r in ranks[m] if r and r <= k) / n:>8.0%}" for k in KS)
            mrr = sum(1 / r for r in ranks[m] if r) / n
            self.stdout.write(f"{m:<8}{hits}{mrr:>8.2f}")
