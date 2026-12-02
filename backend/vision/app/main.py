"""Vision service — Member 1. Routes are ready; implement the functions in app/core/."""

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.common import View
from ajeer_contracts.mock import load_fixture
from ajeer_contracts.vision import CompareRequest, CompareResponse, InspectResponse

from app.config import settings
from app.core import compare as compare_core
from app.core import detect

app = FastAPI(title="AJEER Vision")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"service": "vision", "mock": settings.mock}


@app.post("/inspect", response_model=InspectResponse)
async def inspect(rental_id: str = Form(...), view: View = Form(...), photo: UploadFile = File(...)):
    if settings.mock:
        return load_fixture("vision/inspect.json")
    image_bytes = await photo.read()
    damages = detect.segment_damages(image_bytes, view)
    return InspectResponse(rental_id=rental_id, view=view, damages=damages)


@app.post("/compare", response_model=CompareResponse)
def compare(req: CompareRequest):
    if settings.mock:
        return load_fixture("vision/compare.json")
    damages = compare_core.compare_rental(req.pickup_photos, req.return_photos)
    return CompareResponse(rental_id=req.rental_id, damages=damages)
