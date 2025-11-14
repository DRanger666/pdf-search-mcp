• query_chunks() is calling CrewAI’s Qdrant adapter, which ultimately executes
  crewai/rag/qdrant/client.py:323-364. That search() implementation:

- Validates the collection, builds the query embedding, and calls Qdrant’s
    query_points().
- Passes the raw QueryResponse to _process_search_results() (crewai/rag/qdrant/
    utils.py:136-209).

  _process_search_results() iterates over response.points and builds a Python list
  of dicts—CrewAI’s SearchResult type—where each entry looks like:

  {
      "id": str(point.id),
      "content": payload.get("content", ""),
      "metadata": {k: v for k, v in payload.items() if k != "content"},
      "score": normalized_score,  # cosine similarity normalized to [0,1]
  }

  So client.search(...) always returns list[SearchResult], i.e., raw Qdrant
  hits enriched with the stored payload (content + metadata) plus a normalized
  similarity score. There’s no other structure or object involved—just that list
  of dictionaries.
