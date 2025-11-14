"""
PDF Search MCP Server Package

A simple MCP (Model Context Protocol) server that provides semantic search 
capabilities over PDF documents using CrewAI's PDFSearchTool with Voyage AI embeddings.
"""

from .mcp_pdfsearch import PDFSearchMCPServer
from .config import Config

__version__ = "1.0.0"
__all__ = ["PDFSearchMCPServer", "Config"]
