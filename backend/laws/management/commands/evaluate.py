import time

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from laws.answer import CONFIDENT_THRESHOLD, STOP_THRESHOLD
from laws.eval_questions import CLIENT_QUESTIONS, QUESTIONS, UNANSWERABLE
from laws.management.commands.search import SEARCHES
from laws.search import reranked_search

KS = (1, 3, 5)
# Stop thresholds to compare in --gate mode.
SWEEP = (0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)


def first_hit_rank(chunks, gold):
    """1-based rank of the first chunk whose (law, section) is in gold; None if not retrieved."""
    for rank, chunk in enumerate(chunks, 1):
        if (chunk.law.abbreviation, chunk.section) in gold:
            return rank
    return None


class Command(BaseCommand):
    help = "Measure retrieval quality (hit@k, MRR) per search mode, or the relevance gate (--gate)."

    def add_arguments(self, parser):
        parser.add_argument("--modes", nargs="+", choices=SEARCHES, default=list(SEARCHES))
        parser.add_argument("--gate", action="store_true", help="Top rerank score: answerable vs. unanswerable.")

    def handle(self, *args, modes, gate, **options):
        if gate:
            self.evaluate_gate()
        else:
            self.evaluate_retrieval(modes)

    def evaluate_retrieval(self, modes):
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

    def evaluate_gate(self):
        """Is the stop threshold in the right place? Answerable questions should score above it,
        unanswerable ones below. ~25 s per question on CPU (reranker)."""
        alice = get_user_model().objects.filter(username="alice").first()
        cases = [(q, True, None) for q, _ in QUESTIONS] + [(q, False, None) for q in UNANSWERABLE]
        if alice:
            cases += [(q, True, alice) for q in CLIENT_QUESTIONS]
        else:
            self.stderr.write("No user alice: run load_demo_matters to include CLIENT_QUESTIONS.")

        rows = []
        for i, (question, answerable, user) in enumerate(cases, 1):
            top = reranked_search(question, 1, user)[0]
            rows.append((top.rerank_score, answerable, question, f"{top.law.abbreviation} {top.section}"))
            self.stderr.write(f"{i}/{len(cases)}")

        self.stdout.write(f"{'score':>6}  {'zone':<5} {'kind':<13} question -> top hit")
        for score, answerable, question, hit in sorted(rows):
            zone = "stop" if score < STOP_THRESHOLD else "low" if score < CONFIDENT_THRESHOLD else "high"
            kind = "answerable" if answerable else "UNANSWERABLE"
            self.stdout.write(f"{score:6.3f}  {zone:<5} {kind:<13} {question[:60]} -> {hit}")

        # The two errors a stop threshold can make, for each candidate value.
        answerable_n = sum(1 for r in rows if r[1])
        unanswerable_n = len(rows) - answerable_n
        self.stdout.write(f"\n{'stop at':>8}  {'answerable stopped':>19}  {'unanswerable reach LLM':>23}")
        for t in SWEEP:
            blocked = sum(1 for s, a, *_ in rows if a and s < t)
            leaked = sum(1 for s, a, *_ in rows if not a and s >= t)
            mark = "  <- current" if t == STOP_THRESHOLD else ""
            self.stdout.write(f"{t:>8}  {blocked:>11}/{answerable_n:<7}  {leaked:>15}/{unanswerable_n:<7}{mark}")
