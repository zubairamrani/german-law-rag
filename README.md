# Legal RAG prototype

A retrieval-augmented question-answering prototype over German federal laws, built as a
learning project. It answers questions only from retrieved law text, cites its sources, and
says it doesn't know when the sources don't cover the question.

No LangChain or LlamaIndex: every step (chunking, embedding, search, prompting) is plain Python.

## How it works

```
question
  → hybrid search (pgvector cosine + Postgres full-text, merged with RRF, 30 candidates)
  → rerank (CrossEncoder BAAI/bge-reranker-v2-m3, top 5)
  → relevance gate (top score < 0.02 → "I don't know" without calling the LLM)
  → LLM (local, OpenAI-compatible API) answers from numbered sources, cites [n]
  → React UI shows the answer with clickable sources
```

- **Data:** 15 laws from gesetze-im-internet.de (BGB, HGB, GG, StGB, ZPO, KSchG, BetrVG, AGG,
  TzBfG, BUrlG, ArbZG, GmbHG, BDSG, UWG, UrhG), stored as raw XML.
- **Chunking:** one chunk per §, split by Absatz when a § exceeds 1500 characters (~8,260 chunks).
- **Embeddings:** `BAAI/bge-m3` (1024 dims) via sentence-transformers, run locally on CPU,
  stored in pgvector with an HNSW index.
- **Generation:** any OpenAI-compatible chat API; developed against LM Studio with
  `qwen/qwen3.5-9b`. Answers stream to the UI as NDJSON.
- **Access control:** chunks can belong to a client "matter"; every search starts from
  `search.visible_chunks(user)`, which filters in SQL before ranking (deny by default).
- **Evaluation:** `evaluate` measures hit@1/3/5 and MRR over 18 test questions per search mode;
  `evaluate --gate` checks the relevance gate against answerable and unanswerable questions.

## Stack

Django 5 + PostgreSQL 16 with pgvector · sentence-transformers / PyTorch (CPU) ·
React 19 + TypeScript + Vite · Docker Compose.

## Repository layout

```
backend/
  config/                Django settings (reads .env from the repo root)
  laws/
    models.py            Law, Chunk, Matter
    embeddings.py        model name, chunk_text(), embed()
    search.py            vector, keyword, hybrid, rerank, visible_chunks()
    answer.py            retrieve(), prompt, answer(), stream_answer()
    views.py             /api/ask, /api/ask/stream, /api/login, /api/documents, ...
    eval_questions.py    test questions with gold (law, §)
    management/commands/ fetch_laws, chunk_laws, embed_chunks, search, ask,
                         evaluate, load_demo_matters
  experiments/           embedding similarity experiment (e5 vs bge-m3)
frontend/                React UI
docker-compose.yml       db, backend, frontend
NOTES.md                 learning log
```

## Running it

Requirements: Docker, and LM Studio (or another OpenAI-compatible endpoint) for the LLM.
The LLM runs on the host, not in Docker.

1. Copy the env file and set at least `LLM_MODEL`:
   ```bash
   cp .env.example .env
   ```
2. Start LM Studio, load the model and start its server on port 1235:
   ```bash
   lms load qwen/qwen3.5-9b --gpu max --context-length 16384
   ```
3. Start everything:
   ```bash
   docker compose up --build
   ```
4. On first run, load the data (embedding all chunks takes ~45 min on CPU):
   ```bash
   docker compose exec backend python manage.py migrate
   ```
   ```bash
   docker compose exec backend python manage.py fetch_laws
   ```
   ```bash
   docker compose exec backend python manage.py chunk_laws
   ```
   ```bash
   docker compose exec backend python manage.py embed_chunks
   ```
   ```bash
   docker compose exec backend python manage.py load_demo_matters
   ```
5. Open http://localhost:5173. Demo users `alice` and `bob` (password `demo`) each see one
   fictional client matter.

`chunk_laws` deletes and recreates chunks, so run `embed_chunks` again after it.

### Without the backend container

```bash
docker compose up -d db
```
Then create a venv, install torch for your machine (see `requirements.txt`), then
`pip install -r requirements.txt` and run the same commands with
`.venv/bin/python backend/manage.py <command>`.

## Command line

```bash
docker compose exec backend python manage.py search "§ 626 BGB" --mode hybrid
```
```bash
docker compose exec backend python manage.py ask "Wann ist eine fristlose Kündigung möglich?"
```
```bash
docker compose exec backend python manage.py evaluate
```
```bash
docker compose exec backend python manage.py test laws
```

`ask` options: `-k N`, `--think` (model reasoning, much slower), `--no-rerank`, `--show-prompt`,
`--user alice` (search as that user, including their matter documents).
The tests cover access control on every search path and the prompt; they need the db container.

## Results so far

| Mode    | hit@5 | MRR  |
|---------|-------|------|
| vector  | 72%   | 0.61 |
| keyword | 39%   | 0.21 |
| hybrid  | 44%   | 0.31 |
| rerank  | 83%   | 0.62 |

Hybrid scores below vector alone because equal-weight RRF lets keyword noise push out good
vector hits. The reranker fixes most of that, at ~25 s per question on CPU.

## Known limits

- Everyday-language questions score low on the reranker; query rewriting is the next experiment.
- Gate thresholds come from a small question set.
- Retrieval on CPU makes one answer take ~35–50 s end to end.
- Prototype settings: Django dev server, `DEBUG=True`, CSRF origins set for localhost only.
