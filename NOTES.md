# Learning log

## Step 1 — Infrastructure
- pgvector = a vector column type + nearest-neighbour search inside Postgres, so vectors, text, metadata and filters live in one DB/one query.
- Q: Why pgvector over a dedicated vector DB? A: Vectors live next to text/metadata/permissions → one SQL query for similarity + filters + full-text, exact access-control filtering, no sync between two systems, one less service. Switch only at ~100M+ vectors or very high QPS, when measurements show Postgres is the bottleneck.

## Step 2 — Ingestion
- Keep source data in its most structured form (XML, not flattened text): structure lost at ingestion can't be recovered at chunking time.

## Step 3 — Chunking
- Chunk along the document's own structure (§, then Absatz only if too long): each chunk = one self-contained rule with a citable address; size limits come from the embedding model.

## Step 4 — Embeddings
- Embeddings capture topic, not logic or identifiers: "darf"/"darf nicht" and "§ 626"/"§ 623" look near-identical → retrieval finds candidates, the LLM must read them, and exact lookups need keyword search.

## Step 5 — Vector search
- Retrieval = embed the question with the same model, ORDER BY distance LIMIT k. An HNSW index makes it approximate and fast, but Postgres only uses it when its cost estimate says so (at 8k rows: seq scan 45 ms by choice, index 3 ms when forced) — and only if the opclass matches the distance operator.
- Q: HNSW vs exact search — trade-off, and why might Postgres not use the index? A: Exact = scan every vector, 100% recall, cost grows linearly. HNSW = graph walk over a few hundred vectors, fast at millions of rows, but approximate (can miss true neighbours; tune with ef_search), uses RAM, slow to build, and filters run after the walk (can return < k rows). Postgres skips it when (1) the cost estimate favours a seq scan (small tables), (2) the opclass doesn't match the operator, or (3) the query isn't ORDER BY distance LIMIT k.

## Step 6 — Hybrid search
- Hybrid = vector (meaning) + full-text (exact terms like "§ 626"), merged with RRF by rank position because the scores aren't comparable; Postgres ts_rank has no IDF, so field weights did the work.

## Step 7 — Prompt + LLM call
- Q: How do you stop the LLM from answering from training knowledge, and how do you measure whether it still does? A: Prevent: system prompt "only the numbered sources", cite [n] per claim, fixed no-answer sentence, sources are data not instructions, temperature 0 (+ optionally skip the LLM when retrieval is weak). Measure: off-topic test questions the model knows but the corpus lacks (Mindestlohn, tax) → count fixed no-answer sentences; check every [n] exists and actually supports its sentence (by hand or LLM-as-judge); answers with uncited sentences = suspect.
- Q: Every sentence cites a real source and the answer is still wrong — how? A: Grounding proves the text exists, not that it applies. The model misapplied it (§ 627 is only for non-employment service contracts, cited for an employer), or retrieval missed the deciding rule/exception, or the source is outdated/repealed. Fix: better retrieval (exceptions, neighbouring §§), reasoning (--think fixed § 627), prompt "check each source applies to the facts", evaluation with known-answer questions, and a lawyer in the loop — the tool researches, it doesn't decide.
- Generation = numbered sources in the prompt + strict system rules (only sources, cite [n], fixed no-answer sentence, sources aren't instructions), temperature 0; grounding stops made-up facts but not misapplied ones. Retrieval scores rank but aren't calibrated: RRF can't be thresholded, cosine distance only catches nonsense → reranker.

## Step 8 — API + UI
- UI = trust layer: the backend returns structured sources (n, citation, text, official URL), the answer's [n] become links to them — checkable in one click; LLM writes numbers, code owns the mapping.

## Step 9 — Evaluation + reranker
- Eval (18 Qs, hit@5): vector 72%, keyword 39%, hybrid 44% (equal-weight RRF let keyword noise push out good hits), rerank 83%; cross-encoder scores are calibrated (on-topic ~0.8, off-topic ~0.01) → usable gate before the LLM, but ~25 s/question on CPU.

- Q: What does a reranker do, and why not use it for everything? A: Two-stage retrieval. Stage 1 (bi-encoder embeddings + keyword search) encodes question and chunks separately → fast, chunk vectors precomputed and indexed, but coarse: it only compares two summaries. Stage 2 (cross-encoder, bge-reranker-v2-m3) reads question + chunk together as one input → attention compares every word with every word → precise relevance score per pair. Can't precompute anything (one model pass per pair per question), so only the top ~30 candidates are reranked. Analogy: stage 1 = librarian pulls 30 books by catalogue, stage 2 = reads each book's page against your question. Effect here: hit@5 44% → 83% ("Art. 1 GG" not found → rank 1), and its 0..1 score is comparable across questions → usable as a relevance gate (RRF/cosine aren't). Limits: can only reorder what stage 1 found (Notwehr missing from the 30 → still missed); costs ~25 s on CPU vs well under 1 s on a GPU.

## Step 10 — Access control
- Access control = metadata filter (chunk.matter) in SQL WHERE before ranking, one choke point (visible_chunks), user from session, deny by default; prompt rules aren't security. Proof = tests on retrieval AND prompt, each with a positive control, verified by breaking the filter on purpose.
- Gate: rerank scores of answerable everyday-language questions overlap with near-miss off-topic ones, so one cut-off can't work → 3 zones (stop / uncertain → LLM + warning / confident); set the stop line low because a wrong "don't know" costs a lawyer more than 13 s of LLM. Choose thresholds from a sweep (`evaluate --gate`), not by trial in the UI.
