"""FastAPI Application Factory for Air Waybill Extractor.

Mounts REST and SSE API routers under `/api`, serves local document artifacts under `/artifacts`,
and serves the pre-bundled React Single-Page Application (SPA) on `/`.
"""

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.web.database import DatabaseManager
from src.web.routers.documents import router as documents_router
from src.web.routers.health import router as health_router
from src.web.routers.jobs import router as jobs_router
from src.web.routers.review import router as review_router


def create_app(
    db: DatabaseManager | None = None,
    queue: Any = None,
    lifespan: Any = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title="Air Waybill Extractor API",
        description="Local-first web interface and extraction API for Air Waybills",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Attach database and queue to application state
    if db is None:
        db = DatabaseManager()
        db.init_db()
    app.state.db = db
    app.state.queue = queue

    # Configure CORS for local development (127.0.0.1)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount output directory for artifacts (page images, crops, JSONs)
    output_dir = Path("./output")
    output_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/artifacts",
        StaticFiles(directory=str(output_dir), check_dir=False),
        name="artifacts",
    )

    # Register API routers under /api
    api_prefix = "/api"
    app.include_router(jobs_router, prefix=api_prefix)
    app.include_router(documents_router, prefix=api_prefix)
    app.include_router(review_router, prefix=api_prefix)
    app.include_router(health_router, prefix=api_prefix)

    # Pre-bundled React SPA frontend static mounting
    dist_dir = Path(__file__).parent / "dist"
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount(
            "/assets", StaticFiles(directory=str(assets_dir)), name="static_assets"
        )

    # Serve static assets like favicon.svg and icons.svg if present
    @app.get("/favicon.svg")
    async def get_favicon():
        fav = dist_dir / "favicon.svg"
        if fav.exists():
            return FileResponse(fav)
        return HTMLResponse("", status_code=204)

    @app.get("/icons.svg")
    async def get_icons():
        icons = dist_dir / "icons.svg"
        if icons.exists():
            return FileResponse(icons)
        return HTMLResponse("", status_code=204)

    # SPA Fallback route: serve index.html for root and client-side routes
    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(request: Request, full_path: str):
        # Do not intercept API or artifact requests
        if full_path.startswith(("api/", "artifacts/")):
            return HTMLResponse("Not Found", status_code=404)

        index_file = dist_dir / "index.html"
        if index_file.exists():
            return FileResponse(index_file)

        return HTMLResponse(
            "<html><body><h1>Air Waybill Extractor</h1><p>Frontend assets not found in src/web/dist.</p></body></html>",
            status_code=200,
        )

    return app
