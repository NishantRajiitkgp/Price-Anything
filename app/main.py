import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.llm.parser import LLMConnectionError, parse_task
from app.pricing.engine import estimate_price
from app.schemas import PredictRequest, PredictResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("price_predictor")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(
    title="GTA Task Price Predictor",
    description=(
        "Predicts a price range for ANY free-text task in the "
        "Greater Toronto Area (Canada) market. An LLM decomposes the task into cost "
        "components and reasoning; the engine sums them into a grounded price range."
    ),
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health")
def health() -> dict:
    provider = settings.llm_provider.strip().lower()
    active_model = settings.openai_model if provider == "openai" else settings.groq_model
    key_configured = (
        bool(settings.openai_api_key) if provider == "openai" else bool(settings.groq_api_key)
    )
    return {
        "status": "ok",
        "provider": provider,
        "model": active_model,
        "market": settings.market,
        "currency": settings.currency,
        "api_key_configured": key_configured,
    }


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest) -> PredictResponse:
    try:
        estimate = parse_task(req.task)
    except LLMConnectionError as exc:
        logger.error("Connection problem while estimating %r: %s", req.task, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.error("Configuration error while estimating %r: %s", req.task, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - surface upstream/LLM errors cleanly
        logger.exception("Failed to estimate task %r", req.task)
        raise HTTPException(status_code=502, detail=f"Failed to estimate task: {exc}") from exc

    return estimate_price(req.task, estimate)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
