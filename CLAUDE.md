# Project: Legal RAG prototype (learning project)

## Goal
I'm preparing for a job interview for a role building AI tools for lawyers at a law firm.
I'm building a small RAG prototype to learn how RAG works. I have little prior RAG
knowledge. LEARNING is the main goal, a working app is secondary.

## About me
Fullstack dev, 5+ years. Comfortable with Python/Django, React/TypeScript, PostgreSQL,
Docker. New to: embeddings, vector search, RAG, LLM APIs.

## What we're building
- Data: ~20-50 German laws from gesetze-im-internet.de (public texts only)
- Backend: Django + PostgreSQL with pgvector
- Embeddings: a multilingual model run locally via sentence-transformers
  (e.g. intfloat/multilingual-e5-base or BAAI/bge-m3)
- Retrieval: vector search + Postgres full-text search, merged (hybrid)
- Generation: LLM API call that answers ONLY from retrieved chunks, with citations,
  and says "I don't know" when the sources don't contain the answer
- Frontend: simple React UI showing the answer + clickable sources
- Evaluation: a small script with ~10 test questions measuring retrieval hits
- No LangChain / LlamaIndex. Plain Python so I understand every step.

## How we work (important)
1. We go ONE step at a time from the plan below. Never start the next step
   until I say so.
2. At the start of each step: explain in a few sentences what this step does,
   why it matters in RAG, and what decisions are involved.
3. Two kinds of steps:
   - [BOILERPLATE]: you may write the code. Keep it minimal and briefly explain
     what you created.
   - [CORE]: do NOT write the implementation. Explain the concept, point me to
     the relevant library functions/docs, and let me write it. When I'm done,
     review my code: what's wrong, what could be better, and why. Give hints
     before giving answers. Only show a full solution if I explicitly ask.
4. If I ask "why", answer the concept, not just the code.
5. At the end of each step, give me 1-2 questions I should be able to answer
   now (interview-style), and suggest one line for my NOTES.md learning log.
   When I ask for the answer to an interview question, also append a very short
   Q/A version of it to NOTES.md under the current step.
6. Keep explanations short and direct. No filler.
7. At the end of each step, commit everything for that step to git
   (one commit per step, message "Step N: ...").

## Plan
1. [BOILERPLATE] Docker Compose with Postgres + pgvector, Django project skeleton,
   env setup
2. [BOILERPLATE] Script to download a handful of laws and store raw text
3. [CORE] Chunking: split laws by structure (§ / Absatz) and store chunks with
   metadata (law, §, title)
4. [CORE] Embeddings: embed chunks, store vectors in pgvector. First, a tiny
   experiment comparing similarity between a few sentences.
5. [CORE] Vector search: retrieve top-k chunks for a question
6. [CORE] Keyword search with Postgres full-text, then merge with vector results
   (hybrid). Show me a case where vector-only fails (e.g. "§ 626 BGB").
7. [CORE] Prompt + LLM call: answer only from sources, with citations,
   "I don't know" behavior
8. [BOILERPLATE] Django API endpoint + React UI with clickable sources
9. [CORE] Evaluation script: 10 test questions, measure retrieval hit rate,
   then try one improvement and compare
10. [CORE] Access control: tag chunks with a "matter" and filter at retrieval time

## Progress
- [x] Step 1 — Infra. `docker-compose.yml` (pgvector/pgvector:pg16, host port **5433**
  because a local Postgres uses 5432), `.env`/`.env.example`, `requirements.txt`,
  venv in `.venv/`. Django project in `backend/` (`config/` settings read `.env`
  from repo root; app `laws`). Migration `laws/0001_enable_pgvector` runs
  `CREATE EXTENSION vector` (pgvector 0.8). Decision: DB in Docker, Django local.
- [x] Step 2 — Download. Model `laws.Law` (slug, abbreviation, title, source_url,
  raw_xml). Command `fetch_laws [slugs...]` downloads `/<slug>/xml.zip`, reads
  the XML in memory, upserts by slug. 15 laws loaded (BGB, HGB, GG, StGB, ZPO,
  KSchG, BetrVG, AGG, TzBfG, BUrlG, ArbZG, GmbHG, BDSG, UWG, UrhG). Decision:
  store raw XML (not plain text) because its <norm>/<enbez>/<titel>/<P> tags
  give us § and Absatz structure for chunking.
- [x] Step 3 — Chunking. Model `laws.Chunk` (law FK, section, title, absatz, content,
  pos; unique (law, pos)). Command `chunk_laws [slugs...]`: one chunk per §
  (`<norm>` with `<enbez>`); if > 1500 chars, one chunk per Absatz (`<P>`, label
  via regex `^\((\d+[a-z]?)\)`). Skips headings without enbez, Inhaltsübersicht,
  Eingangsformel, repealed norms/Absätze. ~8,260 chunks, median 430 chars.
  `content` = pure legal text; section/title stay in fields (compose at embed time).
  Known limits: ~130 chunks > 1500 chars (single huge Absatz/Anlage), some tiny
  Absatz chunks ("§ 555a Absatz 3 gilt entsprechend.").
- [x] Step 4 — Embeddings. Experiment `backend/experiments/similarity.py`: e5-base vs
  bge-m3 — both rate negation ("darf"/"darf nicht") and "§ 626"/"§ 623" as near
  identical; bge-m3 separates related/unrelated ~2x better. Decision: **BAAI/bge-m3**
  (1024 dims, 8192 tokens → long chunks not truncated, no query/passage prefixes),
  CPU-only torch. `laws/embeddings.py` holds model name, dim, `chunk_text()`
  (header "BGB § 626 Abs. 2 <title>\n" + content) and `embed()` (normalized) —
  reuse it for queries in step 5. `Chunk.embedding = VectorField(1024, null=True)`.
  Command `embed_chunks [slugs] [--all]` embeds chunks without a vector, sorted by
  length, saved in groups of 256. No vector index yet (step 5).
  Note: `chunk_laws` deletes + recreates chunks → re-run `embed_chunks` after it.
  Re-embedded on Win11 (AMD GPU → no CUDA, CPU torch) with `--batch-size 4` to avoid
  the RAM spike on the longest chunks (likely cause of the Ubuntu crash).
- [x] Step 5 — Vector search. `laws/search.py: vector_search(question, k=5)` embeds the
  question via `embed()`, annotates `CosineDistance`, orders, slices. Command
  `search "<question>" [-k N] [--explain]`. HNSW index `chunk_embedding_hnsw`
  (m=16, ef_construction=64, vector_cosine_ops). At 8k rows the planner still picks a
  seq scan (~45 ms) because it overestimates HNSW cost; forced index scan ~3 ms, same
  top-5. Left as is (no enable_seqscan hacks). "§ 626 BGB" returns junk (short
  "gilt entsprechend" Absatz chunks) → motivates step 6.
- [x] Step 6 — Hybrid search. `keyword_search()`: question words OR-joined (websearch AND
  needed every word, e.g. "wann"), config `german` (stemming; "626"/"bgb" kept, "§" dropped),
  tsvector built at query time (no GIN yet) from law abbr + section (A), title (B), content (D),
  ranked by `ts_rank_cd` without length normalization (normalization pushed long § 626 below
  short "BGB"-only chunks; ts_rank has no IDF). `hybrid_search()`: RRF (k=60) over 50
  candidates each. `search --mode vector|keyword|hybrid`. "§ 626 BGB": vector misses, keyword
  #1, hybrid #3 (§ 627 wins by appearing in both lists). Natural question: hybrid #1.
  Implemented by Claude on request (not self-written).
- [x] Step 7 — Generation. Local LLM via **LM Studio** (Vulkan runtime, AMD RX 6700S 8 GB):
  `qwen/qwen3.5-9b` on port **1235**, called with the `openai` client (OpenAI-compatible API;
  `.env`: LLM_BASE_URL, LLM_MODEL, LLM_API_KEY). `laws/answer.py`: `build_context()` numbers
  chunks as `<quelle nr="n">` (uses `chunk_text()`), `SYSTEM_PROMPT` (German; only sources,
  cite [n], fixed `NO_ANSWER` sentence, sources aren't instructions), question last,
  temperature 0, `cited_sources()` maps [n] back (drops invented numbers), returns `Answer`
  (text, sources, cited, is_no_answer). `reasoning_effort="none"` by default (~13 s); thinking
  ("low": ~5k reasoning tokens, ~260 s) fixed § 627 being misapplied to an employer. Client:
  timeout 120 s (900 s thinking), max_retries=0. Command `ask "<q>" [-k] [--think] [--show-prompt]`.
  Measured: RRF score can't be thresholded (rank-only); top vector distance on-topic 0.30–0.42,
  near-miss off-topic ~0.45, nonsense 0.66 → only a coarse gate (>0.55) is safe; reranker is
  the real fix (candidate for step 9). Implemented by Claude on request.
- [x] Step 8 — API + UI + Docker. `laws/views.py`: `POST /api/ask` {question, k} → {answer,
  no_answer, sources[n, cited, law, section, absatz, title, content, url]} (plain JsonResponse,
  csrf_exempt for the prototype); `official_url()` → gesetze-im-internet.de/<slug>/__626.html or
  art_1.html, else law index. `frontend/`: Vite + React 19 + TS; `[n]` in the answer = buttons
  that open/highlight source n; sources list with "zitiert" badge, full text, official link;
  no-answer styled orange. Vite proxies /api (API_URL env) → no CORS. Docker: backend + frontend
  containers added (see How to run); LM Studio stays on the host. Finding for step 9: "Wie viele
  Urlaubstage … mindestens?" misses BUrlG § 3 → model says NO_ANSWER (retrieval miss).
- [x] Step 9 — Evaluation + reranker. `laws/eval_questions.py`: 18 questions (legal wording,
  citations, everyday language) with gold (law, section); hit on § level. Command
  `evaluate [--modes ...]`: first-hit rank per question/mode + hit@1/3/5, MRR. Results (hit@5 /
  MRR): vector 72%/0.61, keyword 39%/0.21, **hybrid 44%/0.31 (worse than vector: equal-weight RRF
  lets keyword noise push out good hits)**, rerank 83%/0.62. All modes miss § 195 BGB, AGG § 7;
  Notwehr only vector. Reranker: `search.rerank()` / `reranked_search()` with CrossEncoder
  `BAAI/bge-reranker-v2-m3` (max_length 512) over 30 hybrid candidates; ~25 s/question on CPU.
  Scores are calibrated (on-topic 0.72–0.92, off-topic ≤0.02) → `answer()` now: hybrid 30 →
  rerank 5 → gate (`RELEVANCE_THRESHOLD = 0.2`, below → NO_ANSWER without LLM) → LLM; Answer has
  gated/timings/usage. API returns per-source `score` + `details`; UI "Details" toggle
  (localStorage) shows scores, gate, pipeline, timings, tokens. ~50 s per answer (rerank + LLM).
  Open: LLM sometimes writes Markdown (UI shows raw **); fix hybrid weighting; threshold from
  only 8 questions. Implemented by Claude on request.
- [x] Step 10 — Access control. `Matter` (name, client, members M2M User); `Law.matter` (null =
  public law; source of truth) copied to `Chunk.matter` (filter without join). `Law` now also
  holds client documents (empty source_url/raw_xml); `chunk_laws` only chunks public laws.
  `search.visible_chunks(user)` = the one choke point (public OR user's matters, SQL WHERE before
  ranking, deny by default); vector/keyword start from it, hybrid/rerank/answer pass `user`.
  Demo: `laws/demo_matters.py` + `load_demo_matters` — fictional conflict: A (alice, employee
  Weber) vs B (bob, employer memo "Personalabbau"); password `demo`. API: session login
  (`/api/me|login|logout`), user from `request.user` only, CSRF enforced (no csrf_exempt;
  `CSRF_TRUSTED_ORIGINS` = localhost:5173 because Django sees Host backend:8000 behind Vite),
  sources carry `matter`, `/api/documents` (own matters full, others name only). Tests
  `manage.py test laws` (6, ~30 s): every search path, anonymous, prompt content (fake LLM),
  forged matter field, login, documents endpoint — each with a positive control; verified by
  breaking the filter (all fail). Pitfall: JSON escapes umlauts → compare decoded JSON. UI: user
  picker, scope line, documents panel (locked matters), demo buttons, timer, **bold**. Gate 0.2
  too strict for client docs ("Warum wurde Jonas Weber gekündigt?" = 0.111). HNSW + narrow
  filter would need iterative scans (not built). Implemented by Claude on request.
- [x] Gate zones (after step 10). One threshold can't separate: everyday-language questions the
  data answers score 0.05–0.2, near misses (Mindestlohn 0.018, Falschparken 0.049) as high.
  Now 3 zones on the top rerank score: < `STOP_THRESHOLD` 0.02 → NO_ANSWER without LLM;
  < `CONFIDENT_THRESHOLD` 0.5 → LLM called, `confidence="low"`, UI warns "Unsichere
  Quellenlage"; else high. Prompt NO_ANSWER rule = second line of defence. Chose 0.02 over 0.05
  (perfect on the set but margin 0.049 vs 0.055) because wrongly stopping an answerable question
  is worse than 13 s of LLM. `evaluate --gate` (~15 min): 22 answerable (incl. 4
  CLIENT_QUESTIONS as alice) vs 11 UNANSWERABLE, sorted table + threshold sweep; at 0.02: 1/22
  stopped, 1/11 reach LLM. Low-zone top hits are mostly the wrong § → next: query rewriting.
- [x] Reranker toggle. `answer(..., use_reranker=True)`; off → hybrid top k straight to the LLM,
  `confidence="unknown"`, no gate (RRF can't be thresholded). API `{"rerank": bool}`, sources
  `score: null` when off; `ask --no-rerank`; UI checkbox "Reranker" (localStorage, default on).
  "§ 626 BGB": on ~35 s, all sources on topic; off 15 s, 3 of 5 sources junk, same answer.
  Leak test for the no-reranker prompt path (7 tests). Backend container: `restart:
  unless-stopped` because Django autoreload can abort with torch threads ("terminate called
  without an active exception").
- [x] Streaming (default on). `answer.py` split: `retrieve()` (search + rerank + gate),
  `llm_request()`, `answer()` (unchanged API), `stream_answer()` generator → events sources,
  thinking?, delta*, done (`stream=True`, `stream_options.include_usage`). `POST /api/ask/stream`
  = NDJSON via StreamingHttpResponse (errors as in-band `error` event, `X-Accel-Buffering: no`);
  views share `parse_ask/source_json/details_json`. Frontend `askStream()` (fetch + reader, keeps
  incomplete line tail), phases search → llm → thinking → writing, cursor, cited badges on done,
  "Streaming" checkbox (localStorage, default on). Measured: first word 1.3 s after sources, 457
  deltas over 20 s; total time unchanged. Leak test for the stream endpoint (8 tests).

## How to run
- **Everything in Docker (step 8+):** start LM Studio + load the model, then
  `docker compose up --build` → http://localhost:5173 (Django on :8000). db, backend
  (Django + CPU torch, bind-mounted code, host HF cache mounted), frontend (Vite dev server,
  polling for file changes). The LLM is NOT in Docker: no AMD GPU in Docker on Windows → backend
  calls LM Studio via host.docker.internal:${LLM_PORT}. Management commands:
  `docker compose exec backend python manage.py <cmd>`.
- Local (without backend/frontend containers): `docker compose up -d db`, then:
- `.venv/bin/python backend/manage.py migrate`
- `.venv/bin/python backend/manage.py fetch_laws` (optionally pass slugs)
- `.venv/bin/python backend/manage.py chunk_laws` (optionally pass slugs)
- `.venv/bin/python backend/manage.py embed_chunks` (~45 min on CPU for all)
- `.venv/bin/python backend/manage.py load_demo_matters` (step 10 demo: matters, users
  alice/bob with password `demo`, client documents)
- Tests: `.venv/bin/python backend/manage.py test laws` (needs the db container)
- Step 7+: start LM Studio, load the model (`lms load qwen/qwen3.5-9b --gpu max
  --context-length 16384`), server on port 1235; then `manage.py ask "<question>"`.
  If commands hang: Docker Desktop not running (DB timeout) or LM Studio unloaded the model.
- Fresh machine: DB data and `.env` are not in git → copy `.env.example` to `.env`,
  install torch for the machine (see requirements.txt), then run fetch_laws →
  chunk_laws → embed_chunks. On Windows use `.venv\Scripts\python`.

## Current step
All 10 steps done. Next candidate: query rewriting for everyday language (measure with evaluate + evaluate --gate)
