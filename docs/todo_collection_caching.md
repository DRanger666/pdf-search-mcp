# TODO: Context-Aware Caching & Per-PDF Collections

## Objectives
1. **Avoid redundant ingestion**: prevent re-embedding the same PDF on every query.
2. **Isolate chunks per document**: route each PDF to its own Qdrant collection to avoid cross-contamination.

## Proposed Design

### A. Context-Aware Caching
- **Fingerprinting**: compute a stable identifier for each PDF:
  - Hash of the entire file (SHA-256) to catch exact duplicates.
  - Optional metadata-based hash (e.g., normalized title/DOI) to catch re-downloaded copies.
- **Local index**: store `{hash -> {collection_name, last_indexed_at}}` in a lightweight DB (SQLite or JSON in `~/.cache/pdf_search_mcp`).
- **Ingestion flow**:
  1. On CLI invocation, compute fingerprint.
  2. Look up fingerprint in the index:
     - **Miss**: generate collection name, call `pdf_tool.add(...)`, save metadata.
     - **Hit**: skip `add()` and call `pdf_tool.run(query=...)` with no `pdf` argument to reuse existing vectors.

### B. Per-PDF Collections
- **Naming scheme**: derive collection name from the fingerprint (e.g., `pdf_{hash[:12]}`) to ensure uniqueness.
- **Adapter wiring**: ✅ implemented — collections are now derived per PDF (`pdf_{hash[:12]}`) and routed through `Config.apply_qdrant_collection()` with no `QDRANT_COLLECTION` env var.
- **Lifecycle**:
  - Create collection on first ingestion (CrewAI already calls `get_or_create_collection`).
  - Optionally add a `--clear-cache` command to drop a collection when needed.

## Integration Considerations
1. **Where to compute hash**
   - The CLI harness already validates paths; extend it to hash the file before calling `PDFSearchTool`.
   - Expose the fingerprint to `Config` so the MCP server can use the same logic later.

2. **Environment/config changes**
  - Config no longer reads `QDRANT_COLLECTION`; callers must supply the target collection name (e.g., via CLI args or cache lookups). `Config.get_pdfsearch_config()` now requires that name explicitly.
  - Ensure `apply_qdrant_collection()` picks up the new name each time. ✅

3. **Concurrency**
   - If multiple processes hash the same PDF simultaneously, both may try to create the collection. Qdrant handles `get_or_create`, but the local index should handle concurrent writes (use SQLite or file locking).

4. **Cache invalidation**
   - When a PDF changes (different hash), it should be ingested into a new collection.
   - Consider a cleanup command to remove unused collections (requires listing them via Qdrant API and cross-referencing the local index).

5. **Error handling**
   - If ingestion fails mid-way (network issue), ensure the local index isn’t updated so we retry next time.
   - Handle Qdrant collection-name limits (length/characters). Use base32 or trimmed hashes.

## Next Steps
1. Prototype hashing/index storage in the CLI harness.
2. Allow `--collection-name` override (for testing) but default to `pdf_{hash}`.
3. Update `Config`/adapter wiring to accept dynamic collection names.
4. Add commands to inspect/clear the cache (optional but helpful).
5. Once stable, port the same logic into the MCP server so tools share behavior.
