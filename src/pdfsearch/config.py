"""
Configuration management for PDF Search MCP Server.
"""

import os
from pathlib import Path
from typing import Any, Dict

from qdrant_client.models import Distance, VectorParams
from crewai_tools.adapters.crewai_rag_adapter import CrewAIRagAdapter


class Config:
    """Configuration class for PDF Search MCP Server."""

    def __init__(self):
        """Initialize configuration from environment variables."""
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        self.embedder_provider = os.getenv("EMBEDDER_PROVIDER")
        self.embedder_model = os.getenv("EMBEDDER_MODEL")
        self.embedder_api_key = os.getenv("EMBEDDER_API_KEY")
        self.embedder_env_override = os.getenv("EMBEDDINGS_VOYAGEAI_API_KEY")
        self.qdrant_url = os.getenv("QDRANT_URL")
        self.qdrant_api_key = os.getenv("QDRANT_API_KEY")
        self.vector_size = os.getenv("VECTOR_SIZE")
        self.vector_distance = os.getenv("VECTOR_DISTANCE")

        # Validate required configuration
        if not self.embedder_provider:
            raise ValueError(
                "EMBEDDER_PROVIDER environment variable is required")
        if not self.embedder_model:
            raise ValueError("EMBEDDER_MODEL environment variable is required")
        provider = (self.embedder_provider or "").lower()

        if provider == "voyageai":
            if not self.embedder_env_override:
                raise ValueError(
                    "Voyage AI embeddings require EMBEDDINGS_VOYAGEAI_API_KEY"
                )
            self.embedder_api_key = self.embedder_env_override
        else:
            if not self.embedder_api_key:
                raise ValueError(
                    "EMBEDDER_API_KEY is required for provider "
                    f"'{self.embedder_provider}'"
                )
        if not self.qdrant_url:
            raise ValueError("QDRANT_URL environment variable is required")
        if not self.vector_size:
            raise ValueError("VECTOR_SIZE environment variable is required")
        if not self.vector_distance:
            raise ValueError(
                "VECTOR_DISTANCE environment variable is required")

        try:
            self.vector_size = int(self.vector_size)
        except ValueError as exc:
            raise ValueError("VECTOR_SIZE must be an integer") from exc

        try:
            self.vector_distance_enum = Distance[self.vector_distance.upper()]
        except KeyError as exc:
            supported = ", ".join([d.name.title() for d in Distance])
            raise ValueError(
                f"Unsupported VECTOR_DISTANCE '{self.vector_distance}'. "
                f"Supported values: {supported}"
            ) from exc

        self.vector_params = VectorParams(
            size=self.vector_size,
            distance=self.vector_distance_enum,
        )

    def get_pdfsearch_config(self, collection_name: str) -> Dict[str, Dict]:
        """Get CrewAI PDFSearchTool configuration for a specific collection."""
        if not collection_name:
            raise ValueError("collection_name is required")
        api_key = self.embedder_api_key or self.embedder_env_override

        return {
            "embedding_model": {
                "provider": self.embedder_provider,
                "config": {
                    "model": self.embedder_model,
                    "api_key": api_key,
                },
            },
            "vectordb": {
                "provider": "qdrant",
                "config": {
                    "options": {
                        "url": self.qdrant_url,
                        "api_key": self.qdrant_api_key,
                    },
                    "collection_name": collection_name,
                    "vectors_config": self.vector_params,
                },
            },
        }

    def apply_qdrant_collection(self, adapter: Any, collection_name: str) -> None:
        """Ensure CrewAI adapter uses the provided Qdrant collection."""
        if not collection_name:
            raise ValueError("collection_name is required")
        if not isinstance(adapter, CrewAIRagAdapter):
            return

        adapter.collection_name = collection_name
        client = getattr(adapter, "_client", None)
        if client is None:
            raise RuntimeError(
                "CrewAI adapter client is not initialized; ensure PDFSearchTool was "
                "constructed with a valid config before applying collection overrides."
            )

        params: Dict[str, Any] = {"collection_name": collection_name}
        if self.vector_params:
            params["vectors_config"] = self.vector_params

        try:
            # CrewAI adapters expose the underlying Qdrant client and its
            # BaseClient-compatible helper, which will connect to the target
            # collection if it exists or create it with the supplied vector
            # shape (size + distance) if it does not.
            client.get_or_create_collection(**params)
        except Exception:
            # Provisioning failures (network hiccups, auth issues, etc.) will
            # be surfaced when the caller actually ingests or queries, where
            # we can report richer context. We only ensure the adapter points
            # at the desired collection here.
            pass

    def validate_pdf_path(self, pdf_path: str) -> Path:
        """Validate and return PDF file path."""
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        if path.suffix.lower() != '.pdf':
            raise ValueError(f"File must be a PDF: {pdf_path}")
        # Guard against mislabeled files by checking the PDF magic header.
        with path.open('rb') as handle:
            header = handle.read(5)
        if header != b'%PDF-':
            raise ValueError(
                f"File {pdf_path} does not appear to be a valid PDF (missing %PDF- header)"
            )
        return path

    @property
    def debug_enabled(self) -> bool:
        """Check if debug logging is enabled."""
        return self.log_level.upper() == "DEBUG"
