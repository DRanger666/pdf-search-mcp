"""Local cache helpers for PDF hashing metadata (Step 1 rollout)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

CACHE_DIR = Path.home() / ".cache" / "pdf_search_mcp"
CACHE_FILE = CACHE_DIR / "cache.json"


def compute_pdf_hash(pdf_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Return the SHA-256 hash for the given PDF file."""
    hasher = hashlib.sha256()
    with pdf_path.open("rb") as handle:
        # chunk-wise processing avoids loading the entire file into memory at once
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            hasher.update(chunk)
    # the returned 64-character string uniquely represents the PDF's content
    return hasher.hexdigest()


def load_cache() -> Dict[str, Any]:
    """Load the JSON cache file if it exists."""
    if not CACHE_FILE.exists():
        return {}
    try:
        return json.loads(CACHE_FILE.read_text())
    except json.JSONDecodeError:
        return {}


def derive_collection_name(pdf_hash: str, prefix: str = "pdf_") -> str:
    """Derive a deterministic collection name for a PDF hash."""
    short_hash = pdf_hash[:12]
    return f"{prefix}{short_hash}"


def save_cache(cache: Dict[str, Any]) -> None:
    """Persist the cache atomically."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, indent=2))


def get_entry(pdf_hash: str, cache: Dict[str, Any] | None = None) -> Dict[str, Any] | None:
    """Return cached metadata for a PDF hash if it exists."""
    current_cache = cache if cache is not None else load_cache()
    return current_cache.get(pdf_hash)


def update_cache_entry(
    cache: Dict[str, Any],
    pdf_hash: str,
    pdf_path: Path,
    collection_name: str | None = None,
    indexed: bool | None = None,
) -> Dict[str, Any]:
    """Update a cache entry with the latest metadata."""
    existing = cache.get(pdf_hash, {})
    cache[pdf_hash] = {
        "pdf_path": str(pdf_path),
        "collection_name": collection_name or existing.get("collection_name"),
        "indexed": indexed if indexed is not None else existing.get("indexed", False),
        "last_seen": datetime.now(timezone.utc).isoformat(),
    }
    return cache


def set_indexed(
    cache: Dict[str, Any],
    pdf_hash: str,
    pdf_path: Path,
    collection_name: str,
    indexed: bool = True,
) -> Dict[str, Any]:
    """Mark a cache entry as (not) indexed while refreshing metadata."""
    if pdf_hash not in cache:
        raise KeyError(f"Cache entry for hash {pdf_hash} does not exist")
    return update_cache_entry(
        cache,
        pdf_hash,
        pdf_path,
        collection_name=collection_name,
        indexed=indexed,
    )
