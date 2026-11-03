import json
import os
import re

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .answer import RELEVANCE_THRESHOLD, answer
from .search import RERANK_CANDIDATES, RERANK_MODEL


def official_url(chunk):
    """Link to the § on gesetze-im-internet.de, e.g. /bgb/__626.html or /gg/art_1.html."""
    base = f"https://www.gesetze-im-internet.de/{chunk.law.slug}/"
    if m := re.fullmatch(r"§ (\w+)", chunk.section):
        return f"{base}__{m[1]}.html"
    if m := re.fullmatch(r"Art (\w+)", chunk.section):
        return f"{base}art_{m[1]}.html"
    return base  # Anlagen, ranges like "§§ 1 bis 3": fall back to the law's index page


# csrf_exempt: JSON API without login for the local prototype. With sessions/auth this must go.
@csrf_exempt
@require_POST
def ask(request):
    try:
        body = json.loads(request.body)
        question = body["question"].strip()
    except (ValueError, KeyError, AttributeError):
        return JsonResponse({"error": 'Expected JSON {"question": "..."}'}, status=400)
    if not question:
        return JsonResponse({"error": "Empty question"}, status=400)

    result = answer(question, k=int(body.get("k", 5)))
    return JsonResponse(
        {
            "answer": result.text,
            "no_answer": result.is_no_answer,
            # Debug info for the UI's "Details" toggle.
            "details": {
                "gated": result.gated,
                "threshold": RELEVANCE_THRESHOLD,
                "candidates": RERANK_CANDIDATES,
                "reranker": RERANK_MODEL,
                "llm": os.environ["LLM_MODEL"],
                "timings": {stage: round(sec, 2) for stage, sec in result.timings.items()},
                "usage": result.usage,
            },
            "sources": [
                {
                    "n": n,
                    "cited": chunk in result.cited,
                    "score": round(chunk.rerank_score, 3),
                    "law": chunk.law.abbreviation,
                    "section": chunk.section,
                    "absatz": chunk.absatz,
                    "title": chunk.title,
                    "content": chunk.content,
                    "url": official_url(chunk),
                }
                for n, chunk in enumerate(result.sources, 1)
            ],
        }
    )
