"""
Setup configuration for PDF Search MCP Server.
"""

from setuptools import setup, find_packages

setup(
    name="pdf-search-mcp",
    version="1.0.0",
    description="A simple MCP server for PDF semantic search",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.8",
    install_requires=[
        "mcp>=1.0.0",
        "crewai-tools>=0.1.0",
        "python-dotenv>=1.0.0",
        "qdrant-client>=1.5.1",
    ],
    entry_points={
        "console_scripts": [
            "pdf-search-mcp=pdfsearch.mcp_pdfsearch:main",
        ],
    },
)
