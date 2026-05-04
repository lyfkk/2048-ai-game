from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.ai import create_suggestion_provider
from app.api import create_game_router
from app.application import GameService, PreviewMoveUseCase
from app.config import settings
from app.domain import GameEngine


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def create_app() -> FastAPI:
    engine = GameEngine()
    suggestion_provider = create_suggestion_provider(settings=settings, engine=engine)
    game_service = GameService(
        engine=engine,
        suggestion_provider=suggestion_provider,
    )
    preview_move_use_case = PreviewMoveUseCase(engine=engine)

    app = FastAPI(title=settings.app_name)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(create_game_router(game_service, preview_move_use_case))

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        context = {
            "request": request,
            "app_name": settings.app_name,
            "environment": settings.environment,
            "ai_provider": settings.ai_provider,
        }
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=context,
        )

    return app


app = create_app()
