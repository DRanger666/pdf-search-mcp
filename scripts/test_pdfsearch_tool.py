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
    load_cache,
    save_cache,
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
        help="Path to the PDF file to search",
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


def main() -> None:
    load_dotenv()

    args = parse_args()

    config = Config()
    pdf_path = config.validate_pdf_path(args.pdf)
    pdf_hash = compute_pdf_hash(pdf_path)
    collection_name = derive_collection_name(pdf_hash)

    cache = load_cache()
    update_cache_entry(cache, pdf_hash, pdf_path,
                       collection_name=collection_name)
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

    print(
        "Running query '{}' on {} (limit={}, similarity_threshold={}, collection={})...\n".format(
            args.query, pdf_path, args.limit, args.similarity_threshold, collection_name
        )
    )
    try:
        pdf_tool.add(str(pdf_path))
        search_results = query_chunks(
            pdf_tool,
            query=args.query,
            similarity_threshold=args.similarity_threshold,
            limit=args.limit,
        )
    except Exception as exc:
        raise SystemExit(f"PDF search failed: {exc}") from exc

    render_output(search_results, fmt=args.format)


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
    )


def render_output(results: List[Dict[str, Any]], fmt: str) -> None:
    if fmt == "raw":
        print("=== Raw PDFSearchTool Output ===")
        if not results:
            print("No relevant content found.")
            return
        print("Relevant Content:\n")
        print("\n\n".join(entry.get("content", "").rstrip()
              for entry in results))
        return

    entries = format_entries(results)
    if fmt == "json":
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return

    if not entries:
        print("No search results found.")
        return

    print("=== PDF Search Results ===")
    for idx, entry in enumerate(entries, start=1):
        header = entry.get("label", f"Chunk {idx}")
        print(f"\nResult {idx} — {header}")
        print("-" * (len(header) + 12))
        print(entry.get("content", ""))


def format_entries(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize search results for pretty/json output."""
    formatted: List[Dict[str, Any]] = []
    for idx, result in enumerate(results):
        content = (result.get("content") or "").strip()
        metadata = result.get("metadata") or {}
        score = result.get("score")
        chunk_index = metadata.get("chunk_index")
        label = f"Chunk {chunk_index}" if chunk_index is not None else f"Chunk {idx}"
        formatted.append(
            {
                "label": label,
                "content": content,
                "score": score,
                "metadata": metadata,
            }
        )
    return formatted


if __name__ == "__main__":
    main()
