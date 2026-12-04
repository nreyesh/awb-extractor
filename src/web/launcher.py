"""Unified launcher and process supervisor for Air Waybill Extractor.

Supervises the FastMCP microservice on port 8001, manages port pre-flight checks,
and runs the FastAPI web dashboard on http://127.0.0.1:8000.
"""

import asyncio
import logging
import os
import socket
import subprocess
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI

from src.config.settings import settings
from src.web.app import create_app
from src.web.database import DatabaseManager
from src.web.queue import JobQueueManager

logger = logging.getLogger("awb_launcher")


class MCPProcessSupervisor:
    """Manages the child subprocess lifecycle of the FastMCP microservice."""

    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        self.host = host or settings.FASTMCP_HOST
        self.port = port or settings.FASTMCP_PORT
        self.url = f"http://{self.host}:{self.port}/mcp"
        self.health_url = f"http://{self.host}:{self.port}/health"
        self.child_process: subprocess.Popen | None = None
        self.pid: int | None = None

    def is_port_available(self, host: str, port: int) -> bool:
        """Check whether a local port is available to be bound."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, port))
                return True
            except OSError:
                return False

    async def check_health(self) -> bool:
        """Query the FastMCP health endpoint to verify operational connectivity."""
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                resp = await client.get(self.health_url)
                # Primary status is 200 OK from /health; retain fallback codes for backwards compatibility
                return resp.status_code in (200, 400, 404, 405, 406)
        except Exception:
            return False

    async def ensure_started(self) -> None:
        """Ensure the FastMCP microservice is running; spawn child process if absent."""
        if await self.check_health():
            logger.info("FastMCP microservice already running and responsive.")
            return

        if not self.is_port_available(self.host, self.port):
            logger.warning(
                f"Port {self.port} is occupied, but health check failed. Attempting to connect..."
            )
            # Short grace period
            for _ in range(3):
                await asyncio.sleep(0.5)
                if await self.check_health():
                    return
            logger.error(
                f"Port {self.port} is blocked by another process. FastMCP microservice cannot start."
            )
            return

        logger.info(f"Spawning FastMCP server on {self.host}:{self.port}...")
        env = os.environ.copy()
        env["FASTMCP_HOST"] = str(self.host)
        env["FASTMCP_PORT"] = str(self.port)
        self.child_process = subprocess.Popen(
            [sys.executable, "-m", "src.server.mcp_server"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.pid = self.child_process.pid
        logger.info(f"Spawned FastMCP server child process (PID: {self.pid})")

        # Wait for service readiness
        for _ in range(10):
            await asyncio.sleep(0.3)
            if await self.check_health():
                logger.info("FastMCP microservice is ready.")
                return

        logger.warning("FastMCP microservice process started but not yet responding.")

    def stop(self) -> None:
        """Terminate the supervised child process gracefully via SIGTERM."""
        if not self.child_process:
            return

        pid = self.pid
        logger.info(f"Terminating FastMCP child process (PID: {pid})...")
        try:
            self.child_process.terminate()
            self.child_process.wait(timeout=3.0)
        except (subprocess.TimeoutExpired, Exception):
            try:
                self.child_process.kill()
            except Exception:
                pass
        finally:
            self.child_process = None
            self.pid = None
            logger.info(f"FastMCP child process (PID: {pid}) terminated.")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan context coordinating FastMCP, SQLite DB, and background workers."""
    # 1. Initialize SQLite database in WAL mode
    db = getattr(app.state, "db", None) or DatabaseManager()
    db.init_db()
    app.state.db = db

    # 2. Start MCP supervisor
    supervisor = MCPProcessSupervisor()
    await supervisor.ensure_started()
    app.state.supervisor = supervisor

    # 3. Start background job queue workers
    queue = getattr(app.state, "queue", None) or JobQueueManager(db=db)
    await queue.start()
    app.state.queue = queue

    try:
        yield
    finally:
        # Graceful shutdown sequence
        logger.info("Shutting down background workers and microservices...")
        await queue.stop()
        supervisor.stop()


def main() -> None:
    """CLI Entrypoint registered for 'awb-web'."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    supervisor = MCPProcessSupervisor()
    # Pre-flight port check
    if not supervisor.is_port_available("127.0.0.1", 8000):
        print(
            "\n[ERROR] Port 8000 is already in use by another application.\n"
            "Please stop the conflicting process or choose another port before launching awb-web.\n",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\n=======================================================")
    print("  Air Waybill Extractor - Production Web Platform")
    print("  Bound locally: http://127.0.0.1:8000")
    print(f"  FastMCP microservice target: {supervisor.url}")
    print("=======================================================\n")

    app = create_app(lifespan=lifespan)
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
