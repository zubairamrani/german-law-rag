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
