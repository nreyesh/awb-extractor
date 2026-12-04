"""Application configuration and environment settings."""

import os
from pathlib import Path
from typing import Literal, cast

from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()


class Settings:
    """Application runtime settings and configuration constants."""

    # Project directories
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", "./output")).resolve()
    TEMP_DIR: Path = Path(os.getenv("TEMP_DIR", "./temp/crops")).resolve()

    # FastMCP Server settings
    FASTMCP_HOST: str = os.getenv("FASTMCP_HOST", "127.0.0.1")
    FASTMCP_PORT: int = int(os.getenv("FASTMCP_PORT", "8001"))
    FASTMCP_TRANSPORT: Literal["stdio", "http", "sse", "streamable-http"] = cast(
        Literal["stdio", "http", "sse", "streamable-http"],
        os.getenv("FASTMCP_TRANSPORT", "streamable-http"),
    )

    @property
    def fastmcp_url(self) -> str:
        """Returns the full HTTP MCP endpoint URL."""
        return f"http://{self.FASTMCP_HOST}:{self.FASTMCP_PORT}/mcp"

    @property
    def fastmcp_health_url(self) -> str:
        """Returns the FastMCP health check endpoint URL."""
        return f"http://{self.FASTMCP_HOST}:{self.FASTMCP_PORT}/health"

    # Gemini & LLM settings
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

    # LangSmith Observability
    LANGSMITH_TRACING: bool = os.getenv("LANGSMITH_TRACING", "false").lower() in (
        "true",
        "1",
        "yes",
    )
    LANGSMITH_API_KEY: str = os.getenv("LANGSMITH_API_KEY", "")
    LANGSMITH_PROJECT: str = os.getenv("LANGSMITH_PROJECT", "awb-extractor")

    # Domain threshold rules
    AWB_MIN_SECTIONS_REQUIRED: int = 5
    AWB_CONFIDENCE_THRESHOLD: float = 0.85
    MAX_SELF_CORRECTION_ATTEMPTS: int = 2

    def __init__(self) -> None:
        self.ensure_directories()
        self.configure_langsmith()

    def ensure_directories(self) -> None:
        """Ensures that required output and scratch directories exist."""
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self.TEMP_DIR.mkdir(parents=True, exist_ok=True)

    def configure_langsmith(self) -> None:
        """Exports LangChain/LangSmith environment variables if tracing is enabled."""
        if self.LANGSMITH_TRACING and self.LANGSMITH_API_KEY:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = self.LANGSMITH_API_KEY
            os.environ["LANGCHAIN_PROJECT"] = self.LANGSMITH_PROJECT

    def __repr__(self) -> str:
        """Sanitized string representation ensuring no secret leakage in logs or dumps."""
        return (
            f"Settings(FASTMCP_HOST='{self.FASTMCP_HOST}', FASTMCP_PORT={self.FASTMCP_PORT}, "
            f"GEMINI_MODEL='{self.GEMINI_MODEL}', LANGSMITH_TRACING={self.LANGSMITH_TRACING}, "
            f"OUTPUT_DIR='{self.OUTPUT_DIR}')"
        )


# Global singleton instance
settings = Settings()
