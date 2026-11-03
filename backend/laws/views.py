import json
import os
import re

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .answer import CONFIDENT_THRESHOLD, STOP_THRESHOLD, answer, stream_answer
from .demo_matters import MATTERS
from .models import Law, Matter
from .search import RERANK_CANDIDATES, RERANK_MODEL

# Session auth + CSRF: /api/me sets the csrftoken cookie, the frontend sends it back as the
# X-CSRFToken header on every POST. Without that, any website could make a logged-in browser
# call these endpoints.


def official_url(chunk):
    """Link to the § on gesetze-im-internet.de, e.g. /bgb/__626.html or /gg/art_1.html."""
    if chunk.matter_id:
        return None  # client document: no public URL
    base = f"https://www.gesetze-im-internet.de/{chunk.law.slug}/"
    if m := re.fullmatch(r"§ (\w+)", chunk.section):
        return f"{base}__{m[1]}.html"
    if m := re.fullmatch(r"Art (\w+)", chunk.section):
        return f"{base}art_{m[1]}.html"
    return base  # Anlagen, ranges like "§§ 1 bis 3": fall back to the law's index page


def parse_json(request):
    try:
        body = json.loads(request.body)
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def session_info(user):
    """Who is logged in and which matters they can see."""
    return JsonResponse(
        {
            "user": user.username if user.is_authenticated else None,
            "matters": list(user.matters.values_list("name", flat=True)) if user.is_authenticated else [],
            # For the demo login picker only.
            "demo_users": sorted({u for m in MATTERS for u in m["members"]}),
        }
    )


@ensure_csrf_cookie
@require_GET
def me(request):
    """session_info, and hands out the CSRF cookie the frontend needs for POSTs."""
    return session_info(request.user)


@require_POST
def login_view(request):
    body = parse_json(request) or {}
    user = authenticate(request, username=body.get("username"), password=body.get("password"))
    if user is None:
        return JsonResponse({"error": "Invalid credentials"}, status=401)
    login(request, user)
    return session_info(request.user)


@require_POST
def logout_view(request):
    logout(request)
    return session_info(request.user)


def parse_ask(request):
    """(question, k, use_reranker) from the request body, or a 400 JsonResponse."""
    body = parse_json(request)
    question = body.get("question") if body else None
    if not isinstance(question, str):
        return JsonResponse({"error": 'Expected JSON {"question": "..."}'}, status=400)
    if not question.strip():
        return JsonResponse({"error": "Empty question"}, status=400)
    return question.strip(), int(body.get("k", 5)), body.get("rerank", True) is not False


def source_json(n, chunk, cited, use_reranker):
    return {
        "n": n,
        "cited": cited,
        # Rerank score; None without the reranker (RRF scores mean nothing to a reader).
        "score": round(chunk.rerank_score, 3) if use_reranker else None,
        "law": chunk.law.abbreviation,
        "section": chunk.section,
        "absatz": chunk.absatz,
        "title": chunk.title,
        "content": chunk.content,
        "url": official_url(chunk),
        "matter": chunk.matter.name if chunk.matter else None,
    }


def details_json(confidence, sources, timings, usage, use_reranker):
    """Debug info for the UI's "Details" toggle."""
    return {
        "confidence": confidence,
        "stop_threshold": STOP_THRESHOLD,
        "confident_threshold": CONFIDENT_THRESHOLD,
        "candidates": RERANK_CANDIDATES if use_reranker else len(sources),
        "reranker": RERANK_MODEL if use_reranker else None,
        "llm": os.environ["LLM_MODEL"],
        "timings": {stage: round(sec, 2) for stage, sec in timings.items()},
        "usage": usage,
    }


@require_POST
def ask(request):
    parsed = parse_ask(request)
    if isinstance(parsed, JsonResponse):
        return parsed
    question, k, use_reranker = parsed

    # The visible matters come from the session's user, never from the request body.
    result = answer(question, k=k, user=request.user, use_reranker=use_reranker)
    return JsonResponse(
        {
            "answer": result.text,
            "no_answer": result.is_no_answer,
            "details": details_json(result.confidence, result.sources, result.timings, result.usage, use_reranker),
            "sources": [
                source_json(n, chunk, chunk in result.cited, use_reranker)
                for n, chunk in enumerate(result.sources, 1)
            ],
        }
    )


@require_POST
def ask_stream(request):
    """Same as ask, streamed as NDJSON (one JSON event per line): sources, delta*, done."""
    parsed = parse_ask(request)
    if isinstance(parsed, JsonResponse):
        return parsed
    question, k, use_reranker = parsed
    user = request.user  # from the session, never from the body

    def events():
        try:
            for event in stream_answer(question, k=k, user=user, use_reranker=use_reranker):
                if event["type"] == "sources":
                    sources = event["sources"]
                    out = {
                        "type": "sources",
                        "sources": [source_json(n, c, False, use_reranker) for n, c in enumerate(sources, 1)],
                        "details": details_json(event["confidence"], sources, event["timings"], {}, use_reranker),
                    }
                elif event["type"] == "done":
                    result = event["answer"]
                    out = {
                        "type": "done",
                        "answer": result.text,
                        "no_answer": result.is_no_answer,
                        "cited": [n for n, c in enumerate(result.sources, 1) if c in result.cited],
                        "details": details_json(
                            result.confidence, result.sources, result.timings, result.usage, use_reranker
                        ),
                    }
                else:
                    out = event  # thinking / delta are already plain JSON
                yield json.dumps(out, ensure_ascii=False) + "\n"
        except Exception as exc:  # the HTTP status is already sent; report errors in-band
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"

    response = StreamingHttpResponse(events(), content_type="application/x-ndjson")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"  # tells nginx (if ever in front) not to buffer the stream
    return response


@require_GET
def documents(request):
    """All matters for the demo panel: full documents for the user's own matters, only the
    name for the others. Same rule as search: locked content never leaves the server.
    (A real system might hide even the names, since "who is a client" can be confidential.)"""
    user = request.user
    own = set(user.matters.values_list("id", flat=True)) if user.is_authenticated else set()
    matters = []
    for matter in Matter.objects.order_by("name"):
        if matter.id not in own:
            matters.append({"name": matter.name, "accessible": False, "documents": []})
            continue
        matters.append(
            {
                "name": matter.name,
                "client": matter.client,
                "accessible": True,
                "documents": [
                    {
                        "title": doc.title,
                        "abbreviation": doc.abbreviation,
                        "chunks": [
                            {"section": c.section, "title": c.title, "content": c.content}
                            for c in doc.chunks.order_by("pos")
                        ],
                    }
                    for doc in matter.documents.order_by("slug")
                ],
            }
        )
    laws = Law.objects.filter(matter__isnull=True).order_by("abbreviation").values_list("abbreviation", flat=True)
    return JsonResponse({"laws": list(laws), "matters": matters})
