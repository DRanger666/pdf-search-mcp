# TODO: Expose Similarity Scores from CrewAI/Qdrant

## Goal
Extend the PDF search harness (and later the MCP server) so returned results include Qdrant similarity scores alongside the content snippets.

## Current Behavior
- `PDFSearchTool` (CrewAI) wraps `CrewAIRagAdapter`.
- `CrewAIRagAdapter.query()` calls `self._client.search(...)` and receives a list of `SearchResult` objects (which include metadata, IDs, and scores).
- The adapter immediately discards everything but `result["content"]`, returning a plain string of concatenated text. No scores are exposed downstream.

## Proposed Approach
1. **Subclass the Adapter**
   - Create a custom adapter (e.g., `ScoredRagAdapter`) that inherits from `CrewAIRagAdapter`.
   - Override `query()` to return structured items, e.g., `[{"content": ..., "score": ..., "metadata": ...}, ...]`.
   - Optionally keep a string-only fallback for compatibility.

2. **Wire the Adapter into PDFSearchTool**
   - Instantiate `PDFSearchTool` with `adapter=ScoredRagAdapter(...)` while still passing the config dict for embeddings/vectordb.
   - Ensure collection creation logic (vectors_config) is preserved.

3. **Update the Harness Formatting**
   - Detect when the adapter returns structured records and format them like:
     ```
     Result 1 (score=0.82)
     Page: 3
     Snippet: ...
     ```
   - Provide `--format=json` to dump raw structures for debugging.

4. **Plan MCP Integration**
   - Once the harness proves stable, plug the same adapter into the MCP server.
   - Update client responses to include scores (or at least mention them in the text response).

## Potential Roadblocks
- **CrewAI updates**: Future releases may change the adapter base class, so we should pin a compatible version and keep the subclass minimal.
- **Result schema**: Qdrant `SearchResult` objects differ depending on the client version (e.g., some use `ScoreThreshold` or field names like `"score"` vs `"payload"`). Need to confirm with the `qdrant-client` version shipped with CrewAI.
- **Tool compatibility**: Other CrewAI tools expect `query()` to return a string. Ensure our custom adapter is only used in contexts where structured results are acceptable.

## Next Steps
1. Inspect the actual `SearchResult` structure returned by `self._client.search(...)` (print/log during CLI runs).
2. Prototype `ScoredRagAdapter` inside the repository (e.g., `pdfsearch/adapters.py`).
3. Modify `scripts/test_pdfsearch_tool.py` to use the new adapter and update output formatting.
4. Evaluate performance/complexity; if it behaves, replicate the wiring in `mcp_pdfsearch.py`.
