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
