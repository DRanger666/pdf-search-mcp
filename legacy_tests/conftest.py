"""
pytest configuration and fixtures for PDF Search MCP Server tests.
"""

import os
import pytest
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Validate required environment variables
required_env = [
    "EMBEDDER_PROVIDER",
    "EMBEDDER_MODEL",
    "EMBEDDER_API_KEY",
    "QDRANT_URL",
    "VECTOR_SIZE",
    "VECTOR_DISTANCE",
]

missing = [var for var in required_env if not os.getenv(var)]

if missing:
    pytest.skip(
        "Missing required environment variables for tests: "
        + ", ".join(missing)
    )


@pytest.fixture
def test_config():
    """Provide test configuration."""
    from pdfsearch.config import Config
    return Config()


@pytest.fixture
def sample_pdf_path():
    """Provide path to sample PDF for testing."""
    pdf_path = Path(__file__).parent.parent / \
        "sample_pdfs" / "2025_what_does_a_language_model_know_about_proteins_Ruffolo.pdf"
    if not pdf_path.exists():
        pytest.skip(
            f"Sample PDF not found at {pdf_path}. Create sample_pdfs/2025_what_does_a_language_model_know_about_proteins_Ruffolo.pdf to run this test.")
    return pdf_path
