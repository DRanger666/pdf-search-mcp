#!/usr/bin/env python3
"""
PDF Search MCP Server

A simple MCP (Model Context Protocol) server that provides semantic search 
capabilities over PDF documents using CrewAI's PDFSearchTool with Voyage AI embeddings.
"""

import asyncio
import logging
import sys
from typing import Any, Dict, List

try:
    from mcp.server import Server
    from mcp.server.models import InitializationOptions
    from mcp.types import (
        CallToolRequest,
        CallToolResult,
        ListToolsResult,
        TextContent,
        Tool,
    )
except ImportError as e:
    print(f"Error importing MCP: {e}")
    print("Please install MCP: pip install mcp")
    sys.exit(1)

try:
    from crewai_tools import PDFSearchTool
except ImportError as e:
    print(f"Error importing CrewAI Tools: {e}")
    print("Please install CrewAI Tools: pip install crewai-tools")
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError as e:
    print(f"Error importing python-dotenv: {e}")
    print("Please install python-dotenv: pip install python-dotenv")
    sys.exit(1)

try:
    from .config import Config
except ImportError:  # pragma: no cover - fallback for direct execution
    from pdfsearch.config import Config

BOOTSTRAP_COLLECTION = "pdf_search_bootstrap"


class PDFSearchMCPServer:
    """MCP Server for PDF semantic search using CrewAI PDFSearchTool."""

    def __init__(self):
        """Initialize the MCP server."""
        load_dotenv()

        self.config = Config()
        self.server = Server("pdf-search-mcp")
        self.pdf_tool = None
        self.logger = self._setup_logging()
        self.bootstrap_collection = BOOTSTRAP_COLLECTION

    def _setup_logging(self) -> logging.Logger:
        """Setup structured logging."""
        log_level = self.config.log_level.upper()
        logging.basicConfig(
            level=getattr(logging, log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        return logging.getLogger("pdf-search-mcp")

    async def list_tools(self) -> List[Tool]:
        """List available tools."""
        return [
            Tool(
                name="search_pdf",
                description="Index (if needed) and semantically search a PDF document using CrewAI PDFSearchTool with preferred embeddings",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "pdf_path": {
                            "type": "string",
                            "description": "Path to the PDF file to search"
                        },
                        "query": {
                            "type": "string",
                            "description": "Search query to find relevant content"
                        },
                    },
                    "required": ["pdf_path", "query"]
                }
            )
        ]

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> CallToolResult:
        """Handle tool call."""
        if name != "search_pdf":
            raise ValueError(f"Unknown tool: {name}")

        try:
            return await self._search_pdf(arguments)
        except Exception as e:
            self.logger.error(f"Error in {name}: {e}")
            return CallToolResult(
                content=[TextContent(
                    type="text",
                    text=f"Error: {str(e)}"
                )],
                isError=True
            )

    async def _search_pdf(self, args: Dict[str, Any]) -> CallToolResult:
        """Search PDF using CrewAI PDFSearchTool."""
        pdf_path = args.get("pdf_path")
        query = args.get("query")

        # Validate inputs
        if not pdf_path or not query:
            raise ValueError("Both pdf_path and query are required")

        pdf_file = self.config.validate_pdf_path(pdf_path)

        self.logger.info(f"Searching PDF: {pdf_path} with query: '{query}'")

        # Initialize PDFSearchTool with configuration from Config
        try:
            if self.pdf_tool is None:
                crewai_config = self.config.get_pdfsearch_config(
                    self.bootstrap_collection)
                self.pdf_tool = PDFSearchTool(config=crewai_config)
                self.config.apply_qdrant_collection(
                    self.pdf_tool.adapter, collection_name=self.bootstrap_collection)

            # Add PDF to tool
            self.pdf_tool.add(str(pdf_file))

            # Perform search
            result = self.pdf_tool.run(query=query)

            # Format results for MCP response
            formatted_result = self._format_search_results(result)

            return CallToolResult(
                content=[TextContent(
                    type="text",
                    text=formatted_result
                )]
            )

        except Exception as e:
            self.logger.error(f"PDF search failed: {e}")
            raise

    def _format_search_results(self, results: str) -> str:
        """Format search results for MCP response."""
        # Parse and format the results from PDFSearchTool
        # This is a simplified formatting - in production, you'd want to parse
        # the actual results and format them nicely
        return f"PDF Search Results:\n{results}"

    async def run(self):
        """Run the MCP server."""
        self.logger.info("Starting PDF Search MCP Server")

        # Initialize PDFSearchTool on startup to validate configuration
        try:
            crewai_config = self.config.get_pdfsearch_config(
                self.bootstrap_collection)
            test_tool = PDFSearchTool(config=crewai_config)
            self.config.apply_qdrant_collection(
                test_tool.adapter, collection_name=self.bootstrap_collection)
            self.logger.info(
                "PDFSearchTool configuration validated successfully")
        except Exception as e:
            self.logger.error(f"PDFSearchTool configuration failed: {e}")
            return

        async def handle_request(request):
            if isinstance(request, CallToolRequest):
                return await self.call_tool(request.params.name, request.params.arguments)
            else:
                raise ValueError(f"Unsupported request type: {type(request)}")

        await self.server.run(
            InitializationOptions(
                server_name="pdf-search-mcp",
                server_version="1.0.0",
                capabilities={
                    "tools": {}
                }
            ),
            handle_request
        )


async def main():
    """Main entry point."""
    server = PDFSearchMCPServer()
    try:
        await server.run()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    except Exception as e:
        print(f"Server error: {e}")


if __name__ == "__main__":
    asyncio.run(main())
