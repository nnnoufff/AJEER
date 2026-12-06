"""Vision service — Member 1. Routes call the functions in app/core/."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.common import View
from ajeer_contracts.mock import load_fixture
from ajeer_contracts.vision import CompareRequest, CompareResponse, InspectResponse

from app.config import settings
from app.core import compare as compare_core
from app.core import detect

log = logging.getLogger("vision")

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load the model once at startup. If it fails the service still starts (health shows it)
    # and /inspect, /compare answer 503 until the weights are in place.
    if not settings.mock:
        try:
            detect.get_model()
            log.info("vision model loaded from %s", settings.model_path)
            detect.get_car_locator()  # first run downloads yolov8n.pt (6 MB)
        except detect.ModelNotLoaded as e:
            log.error("%s", e)
    yield


app = FastAPI(title="AJEER Vision", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _model_loaded() -> bool:
    try:
        detect.get_model()
        return True
    except detect.ModelNotLoaded:
        return False


@app.get("/health")
def health():
    body = {"service": "vision", "mock": settings.mock}
    if not settings.mock:
        body["model_loaded"] = _model_loaded()
        body["model_path"] = settings.model_path
        body["car_filter"] = detect.get_car_locator() is not None
    return body


@app.post("/inspect", response_model=InspectResponse)
async def inspect(rental_id: str = Form(...), view: View = Form(...), photo: UploadFile = File(...)):
    if settings.mock:
        return load_fixture("vision/inspect.json")
    image_bytes = await photo.read()
    if not image_bytes:
        raise HTTPException(422, "empty photo")
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "photo larger than 25 MB")
    try:
        damages = await run_in_threadpool(detect.segment_damages, image_bytes, view)
    except detect.BadImage as e:
        raise HTTPException(422, str(e)) from e
    except detect.ModelNotLoaded as e:
        raise HTTPException(503, str(e)) from e
    return InspectResponse(rental_id=rental_id, view=view, damages=damages)


@app.post("/compare", response_model=CompareResponse)
def compare(req: CompareRequest):
    if settings.mock:
        return load_fixture("vision/compare.json")
    try:
        damages = compare_core.compare_rental(req.pickup_photos, req.return_photos)
    except compare_core.PhotoPathError as e:
        raise HTTPException(400, str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(404, f"return photo not found: {e.filename}") from e
    except detect.BadImage as e:
        raise HTTPException(422, str(e)) from e
    except detect.ModelNotLoaded as e:
        raise HTTPException(503, str(e)) from e
    return CompareResponse(rental_id=req.rental_id, damages=damages)
