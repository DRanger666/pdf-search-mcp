"""Tests for PDF Search MCP Server."""

import asyncio
import os

import pytest

from qdrant_client.models import Distance

from pdfsearch import Config, PDFSearchMCPServer


class TestServerInitialization:
    """Test server initialization."""

    def test_server_initialization(self):
        """Test server initialization."""
        server = PDFSearchMCPServer()
        assert server is not None
        assert server.config.embedder_api_key

    def test_list_tools(self, test_config):
        """Test tool listing."""
        server = PDFSearchMCPServer()
        tools = asyncio.run(server.list_tools())
        assert len(tools) == 1
        assert tools[0].name == "search_pdf"


class TestConfiguration:
    """Test configuration management."""

    def test_config_loading(self):
        """Test configuration loading."""
        config = Config()
        assert config.embedder_api_key is not None
        assert len(config.embedder_api_key) > 0
        assert config.log_level == "INFO"
        assert config.embedder_provider == "voyageai"

    def test_pdfsearch_config(self):
        """Test PDFSearchTool configuration."""
        config = Config()
        collection_name = "test_collection"
        pdfsearch_config = config.get_pdfsearch_config(collection_name)

        assert "embedding_model" in pdfsearch_config
        assert (
            pdfsearch_config["embedding_model"]["provider"]
            == os.getenv("EMBEDDER_PROVIDER")
        )
        assert (
            pdfsearch_config["embedding_model"]["config"]["model"]
            == os.getenv("EMBEDDER_MODEL")
        )
        assert pdfsearch_config["vectordb"]["provider"] == "qdrant"
        vectors_config = pdfsearch_config["vectordb"]["config"]["vectors_config"]
        assert vectors_config.size == int(os.getenv("VECTOR_SIZE"))
        assert vectors_config.distance == Distance[os.getenv("VECTOR_DISTANCE").upper()]
        assert pdfsearch_config["vectordb"]["config"]["collection_name"] == collection_name


class TestPDFValidation:
    """Test PDF path validation."""

    def test_valid_pdf_path(self, sample_pdf_path):
        """Test valid PDF path validation."""
        config = Config()
        validated_path = config.validate_pdf_path(str(sample_pdf_path))
        assert validated_path.exists()
        assert validated_path.suffix.lower() == '.pdf'

    def test_nonexistent_pdf_path(self):
        """Test nonexistent PDF path validation."""
        config = Config()
        with pytest.raises(FileNotFoundError):
            config.validate_pdf_path("nonexistent.pdf")

    def test_non_pdf_file(self, tmp_path):
        """Test non-PDF file validation."""
        config = Config()
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("Not a PDF")

        with pytest.raises(ValueError, match="File must be a PDF"):
            config.validate_pdf_path(str(txt_file))


class TestPDFSearch:
    """Test PDF search functionality."""

    @pytest.mark.asyncio
    async def test_pdf_search(self, sample_pdf_path):
        """Test actual PDF search functionality."""
        server = PDFSearchMCPServer()

        result = await server.call_tool("search_pdf", {
            "pdf_path": str(sample_pdf_path),
            "query": "machine learning",
            "top_k": 3
        })

        assert result.isError is False
        assert "PDF Search Results" in result.content[0].text

    @pytest.mark.asyncio
    async def test_pdf_search_multiple_terms(self, sample_pdf_path):
        """Test PDF search with multiple terms."""
        server = PDFSearchMCPServer()

        # Test search for "machine learning"
        result_ml = await server.call_tool("search_pdf", {
            "pdf_path": str(sample_pdf_path),
            "query": "machine learning",
            "top_k": 2
        })

        assert result_ml.isError is False
        assert "PDF Search Results" in result_ml.content[0].text

        # Test search for "neural networks"
        result_nn = await server.call_tool("search_pdf", {
            "pdf_path": str(sample_pdf_path),
            "query": "neural networks",
            "top_k": 2
        })

        assert result_nn.isError is False
        assert "PDF Search Results" in result_nn.content[0].text
