# GPT Codex Debugging Notes – PDFSearchTool `vectordb` Config
> Legacy debugging memo (historical reference only; APIs may have changed).

## Evidence Sources
- CrewAI PDFSearchTool docs (Brave result): https://docs.crewai.com/en/tools/file-document/pdfsearchtool  
  (mirrors `docs/en/tools/file-document/pdfsearchtool.mdx` in https://github.com/crewAIInc/crewAI)
- CrewAI tools repository (GitHub MCP search target): https://github.com/crewAIInc/crewAI-tools  
  Concrete source file reviewed: `lib/crewai-tools/src/crewai_tools/tools/rag/rag_tool.py`
- CrewAI core repository (GitHub MCP search target): https://github.com/crewAIInc/crewAI  
  Files referenced:  
  - `lib/crewai-tools/src/crewai_tools/tools/pdf_search_tool/pdf_search_tool.py`  
  - `lib/crewai/src/crewai/rag/qdrant/config.py`
- Context7 documentation snapshot: `/websites/crewai` (topic “Configure Custom LLM and Embeddings for PDFSearchTool”)

## Key Takeaways

- The CrewAI `PDFSearchTool` inherits from `RagTool`, and its `config` argument is parsed by `RagTool._parse_config`. That parser explicitly looks for a top-level `"vectordb"` entry with a `"provider"` and provider-specific `"config"`, and currently only `"chromadb"` and `"qdrant"` are supported providers (`lib/crewai-tools/src/crewai_tools/tools/rag/rag_tool.py:59-133` in https://github.com/crewAIInc/crewAI).

- The official PDF RAG Search guide shows the expected structure:

  ```python
  from crewai_tools import PDFSearchTool

  tool = PDFSearchTool(
      config={
          "embedding_model": {
              "provider": "voyageai",
              "config": {"model": "voyage-code-3", "api_key": "..."}
          },
          "vectordb": {
              "provider": "qdrant",  # or "chromadb"
              "config": {
                  # Qdrant example
                  # "vectors_config": VectorParams(size=1536, distance=Distance.COSINE),
                  # plus typical Qdrant client options (url/api key or local path)
              }
          }
      }
  )
  ```

  The docs emphasize that a vector DB configuration is required “because generated embeddings must be stored and queried from a vectordb,” and that the collection name is managed internally (`docs/en/tools/file-document/pdfsearchtool.mdx`, mirrored at https://docs.crewai.com/en/tools/file-document/pdfsearchtool).

- For Qdrant, that `config` payload is passed straight into `QdrantConfig`, which accepts `options` (host, API key, etc.) and an optional `vectors_config` (`qdrant_client.models.VectorParams`) to describe vector size and distance (`lib/crewai/src/crewai/rag/qdrant/config.py:6-42` in https://github.com/crewAIInc/crewAI).

- CrewAI’s Context7 documentation reiterates that `PDFSearchTool` accepts a `config=dict(...)` when you need to override the default LLM/embedding setup, so supplying the `vectordb` block is the documented way to make it talk to your own vector store rather than the built-in defaults (Context7 resource `/websites/crewai`, “Configure Custom LLM and Embeddings for PDFSearchTool”).

## Putting It Together

1. **Does it accept a vectordb config?** Yes. Any `config` dict you pass to `PDFSearchTool` is routed through `RagTool`, which expects `"vectordb": {"provider": "...", "config": {...}}`. Omitting it means the adapter falls back to Chroma with in-memory defaults, but the docs and code both assume you will provide a real vectordb definition for production use.

2. **Correct format?**
   - Top-level keys: at least `"embedding_model"` (or `"embedder"` in older README examples) and `"vectordb"`.
   - `"embedding_model"`: specify `"provider"` (e.g., `"voyageai"`, `"openai"`, `"google-generativeai"`, etc.) and a `"config"` dict containing that provider’s model name plus any auth tokens.
   - `"vectordb"`: specify `"provider"` (`"chromadb"` or `"qdrant"`) and a `"config"` dict.
     - **ChromaDB**: pass optional `settings` or leave empty to use the default persistent directory (`docs/en/tools/file-document/pdfsearchtool.mdx`).
     - **Qdrant**: populate the `config` with whatever `QdrantConfig` expects: e.g., `{"options": {"url": "https://...", "api_key": "..."}, "vectors_config": VectorParams(size=1536, distance=Distance.COSINE)}`. The tool’s collection name defaults to `rag_tool_collection`, so you normally don’t set it yourself.

Therefore the implementation plan should keep using the `config={"embedding_model": {...}, "vectordb": {...}}` shape shown above; it’s both documented and enforced by the current CrewAI source.
