from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.agents.orchestrator import DisasterOrchestrator
from app.api.routes import router as api_router
from app.core.config import settings
from app.core.exceptions import DisasterAIError

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.orchestrator = DisasterOrchestrator(storage_dir=settings.data_path)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Multi-Agent Geospatial Disaster Assessment & Response Platform",
        lifespan=lifespan,
    )

    @app.exception_handler(DisasterAIError)
    async def domain_exception_handler(request: Request, exc: DisasterAIError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    app.include_router(api_router)

    @app.get("/health", tags=["System"])
    async def health_check():
        return {
            "status": "healthy",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
        }

    @app.get("/", response_class=HTMLResponse, tags=["UI"])
    async def dashboard(request: Request):
        index_file = BASE_DIR / "templates" / "index.html"
        return HTMLResponse(content=index_file.read_text(encoding="utf-8"))

    return app


app = create_app()
