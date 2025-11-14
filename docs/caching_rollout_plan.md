# Incremental Plan for Context-Aware Caching

## Step 1 – Fingerprint & Cache Skeleton
- Extend the CLI harness to compute SHA-256 for every PDF before invoking `PDFSearchTool`.
- Persist `{pdf_path, hash, collection_name?, last_seen}` to a JSON file in `~/.cache/pdf_search_mcp/cache.json` (or repo-local for now).
- Provide helper functions (`load_cache()`, `save_cache()`, `get_entry(hash)`), but keep CrewAI calls unchanged.

## Step 2 – Dynamic Collection Assignment
- When hashing a PDF, derive `collection_name = f"pdf_{hash[:12]}"`.
- Pass that collection name into `Config.apply_qdrant_collection()` so CrewAI writes/reads from per-PDF collections, even though we still call `run(pdf=...)` each time.

## Step 3 – Skip Re-ingestion on Cache Hit
- Introduce an ingestion flag (`indexed=True/False`) in the cache entry. Only set it after `pdf_tool.add()` (or `run(pdf=...)`) succeeds.
- On cache hit (`indexed=True`), skip the `pdf` argument and call `pdf_tool.run(query=...)` to reuse existing vectors.
- On miss or `indexed=False`, ingest (call `pdf_tool.add()`), then update the cache.

## Step 4 – CLI Controls & Inspection
- Add CLI flags: `--list-cache`, `--clear-cache`, and `--collection-name` (manual override).
- Display cache contents (hash, pdf path, collection, last indexed) to aid debugging.
- Ensure `--clear-cache` removes the JSON entry and, optionally, drops the Qdrant collection via API.

## Step 5 – Concurrency & Error Hardening
- Guard cache writes with file locking (e.g., `fcntl` or portalocker) or migrate to SQLite if races surface.
- Handle failed ingestions: if `pdf_tool.add()` raises, do not set `indexed=True`.
- Validate collection-name length/characters and escape anything invalid.

## Step 6 – Promote to MCP Server
- Extract the hashing/cache helpers into a shared module (e.g., `src/pdfsearch/cache.py`).
- Update `src/pdfsearch/mcp_pdfsearch.py` to reuse the cache module, ensuring both CLI and MCP share the exact caching behavior.
