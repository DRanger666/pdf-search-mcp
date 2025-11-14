"""Simple CLI harness to validate CrewAI PDFSearchTool configuration."""

import argparse
import json
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv
except ImportError as exc:  # pragma: no cover - convenience script
    raise SystemExit(
        "Missing dependency python-dotenv. Install with `pip install python-dotenv`."
    ) from exc

try:
    from crewai_tools import PDFSearchTool
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Missing dependency crewai-tools. Install with `pip install crewai-tools`."
    ) from exc

from pdfsearch.cache import (
    compute_pdf_hash,
    derive_collection_name,
    get_entry,
    load_cache,
    save_cache,
    set_indexed,
    update_cache_entry,
)
from pdfsearch.config import Config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run CrewAI PDFSearchTool with local configuration for debugging."
    )
    parser.add_argument(
        "--pdf",
        required=True,
        help="Path to PDF file to search",
    )
    parser.add_argument(
        "--query",
        required=True,
        help="Semantic search query",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of results to return (default: 5)",
    )
    parser.add_argument(
        "--similarity-threshold",
        type=float,
        default=0.6,
        help="Minimum similarity score for matches (default: 0.6)",
    )
    parser.add_argument(
        "--format",
        choices=["pretty", "raw", "json"],
        default="pretty",
        help="How to display results (default: pretty)",
    )
    return parser.parse_args()


def query_chunks(
    pdf_tool: PDFSearchTool,
    query: str,
    similarity_threshold: float | None = None,
    limit: int | None = None,
) -> List[Dict[str, Any]]:
    """Query CrewAI directly to retrieve structured search results."""
    adapter = pdf_tool.adapter
    client = getattr(adapter, "_client", None)
    if client is None:
        raise RuntimeError("PDFSearchTool adapter client is not initialized.")
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else adapter.similarity_threshold
    )
    result_limit = (
        limit
        if limit is not None
        else adapter.limit
    )
    return client.search(
        collection_name=adapter.collection_name,
        query=query,
        limit=result_limit,
        score_threshold=threshold,
    )  # Result: list[SearchResult], i.e. list of dicts from CrewAI's adapter
    # shaped as {"id": str, "content": str, "metadata": {...}, "score": float}.
    # "content" is the raw chunk saved in Qdrant payload, and "score" is Qdrant's
    # cosine similarity normalized into the [0, 1] range.


def render_output(results: List[Dict[str, Any]], fmt: str) -> None:
    if not results:
        print("No relevant search results found.")
        return

    if fmt == "raw":
        print("=== Raw PDFSearchTool Output ===")
        print("Relevant Content:\n")
        print("\n\n".join(entry.get("content", "").rstrip()
              for entry in results))
        return

    entries = format_entries(results)
    if fmt == "json":
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return

    print("=== PDF Search Results ===")
    for idx, entry in enumerate(entries, start=1):
        chunk_index = entry["chunk_index"]
        score = entry.get("score", 0.0)
        point_id = entry.get("point_id", "unknown")
        print(
            f"\nResult {idx} — Chunk {chunk_index} (score={score:.3f}, id={point_id})"
        )
        print("-" * (len(f"Chunk {chunk_index}") + 12))
        print(entry.get("content", ""))


def format_entries(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize search results for pretty/json output."""
    formatted: List[Dict[str, Any]] = []
    for result in results:
        content = result.get("content", "")
        metadata = result.get("metadata") or {}
        score = result.get("score")
        point_id = result.get("id")
        chunk_index = metadata.get("chunk_index")
        if chunk_index is None:
            raise KeyError(
                "Missing chunk_index in metadata; ingestion must preserve chunk ordering."
            )
        formatted.append(
            {
                "chunk_index": chunk_index,
                "content": content,
                "score": score,
                "point_id": point_id,
                "metadata": metadata,
            }
        )
    return formatted


def main() -> None:
    load_dotenv()

    args = parse_args()

    config = Config()
    pdf_path = config.validate_pdf_path(args.pdf)
    pdf_hash = compute_pdf_hash(pdf_path)
    derived_collection = derive_collection_name(pdf_hash)

    cache = load_cache()
    cache_entry = get_entry(pdf_hash, cache)

    indexed = bool(cache_entry.get("indexed")) if cache_entry else False
    collection_name = (
        cache_entry.get("collection_name")
        if cache_entry and cache_entry.get("collection_name")
        else derived_collection
    )

    update_cache_entry(
        cache,
        pdf_hash,
        pdf_path,
        collection_name=collection_name,
        indexed=indexed,
    )
    save_cache(cache)

    print(
        f"PDF fingerprint recorded (hash={pdf_hash[:12]}..., collection={collection_name})."
    )

    print("Initializing PDFSearchTool with current environment configuration...\n")
    crewai_config = config.get_pdfsearch_config(collection_name)
    pdf_tool = PDFSearchTool(
        config=crewai_config,
        limit=args.limit,
        similarity_threshold=args.similarity_threshold,
    )
    config.apply_qdrant_collection(
        pdf_tool.adapter, collection_name=collection_name
    )

    if indexed:
        print(
            "Cache hit for hash {} — skipping ingestion and using collection '{}'.".format(
                pdf_hash[:12], collection_name
            )
        )
    else:
        print("No indexed cache entry found; ingesting PDF into Qdrant...")

    print(
        "Running query '{}' on {} (limit={}, similarity_threshold={}, collection={})...\n".format(
            args.query, pdf_path, args.limit, args.similarity_threshold, collection_name
        )
    )
    try:
        if not indexed:
            pdf_tool.add(str(pdf_path))
            set_indexed(
                cache,
                pdf_hash,
                pdf_path,
                collection_name=collection_name,
                indexed=True,
            )
            save_cache(cache)

        search_results = query_chunks(
            pdf_tool,
            query=args.query,
            similarity_threshold=args.similarity_threshold,
            limit=args.limit,
        )
    except Exception as exc:
        raise SystemExit(f"PDF search failed: {exc}") from exc

    render_output(search_results, fmt=args.format)


if __name__ == "__main__":
    main()
