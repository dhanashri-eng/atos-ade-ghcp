"""Minimal Starlette API for local implementation and demonstration."""

import asyncio
import re
from pathlib import Path

from pydantic import BaseModel, Field
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from gwam_dl_ingestion_automation.app.flow_guard import IngestionFlowGuard, IntakeRequest
from gwam_dl_ingestion_automation.core.copilot_runtime import ask_source_intake_agent
from gwam_dl_ingestion_automation.core.ingestion_config import build_ingestion_request, GENERATED_CONFIGS_ROOT, GENERATED_NOTEBOOKS_ROOT
from gwam_dl_ingestion_automation.core.data_ingestion import get_ingested_file, ingest_csv
from gwam_dl_ingestion_automation.core.file_intake import build_file_ingestion_plan
from gwam_dl_ingestion_automation.core.xml_ingestion import ingest_xml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
UI_PAGE = PROJECT_ROOT / "static" / "index.html"


class IntakeBody(BaseModel):
    source_name: str = Field(min_length=1)
    source_type: str
    lob: str


class ChatBody(BaseModel):
    message: str = Field(min_length=1)
    source_type: str | None = None


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "gwam-dl-ingestion-automation", "environment": "local"})


async def demo_intake(request: Request) -> JSONResponse:
    body = IntakeBody.model_validate(await request.json())
    stage = IngestionFlowGuard().validate_intake(
        IntakeRequest(body.source_name, body.source_type, body.lob)
    )
    return JSONResponse({"status": "accepted", "stage": stage, "side_effects": False})


async def chat(request: Request) -> JSONResponse:
    body = ChatBody.model_validate(await request.json())
    try:
        result = build_ingestion_request(body.message)
        return JSONResponse(result.to_dict())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


async def ingest_chat(request: Request) -> JSONResponse:
    body = ChatBody.model_validate(await request.json())
    try:
        result = build_ingestion_request(body.message, body.source_type)
        return JSONResponse(result.to_dict())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


async def serve_config(request: Request) -> FileResponse:
    filename = request.path_params["filename"]
    candidate = (GENERATED_CONFIGS_ROOT / Path(filename)).resolve()
    if not candidate.is_file() or not candidate.is_relative_to(GENERATED_CONFIGS_ROOT.resolve()):
        raise HTTPException(status_code=404, detail="config not found")
    return FileResponse(candidate, media_type="application/json", filename=candidate.name)


async def serve_notebook(request: Request) -> FileResponse:
    filename = request.path_params["filename"]
    candidate = (GENERATED_NOTEBOOKS_ROOT / Path(filename)).resolve()
    if not candidate.is_file() or not candidate.is_relative_to(GENERATED_NOTEBOOKS_ROOT.resolve()):
        raise HTTPException(status_code=404, detail="notebook not found")
    return FileResponse(candidate, media_type="text/plain", filename=candidate.name)


async def upload_and_ingest(request: Request) -> JSONResponse:
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "filename"):
        raise HTTPException(status_code=400, detail="provide a CSV file in the file form field")
    try:
        result = ingest_csv(upload.filename or "", await upload.read())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    payload = result.to_dict()
    payload["download_url"] = f"/api/ingested/{result.output_filename}"
    return JSONResponse(payload, status_code=201)


async def upload_xml_and_ingest(request: Request) -> JSONResponse:
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "filename"):
        raise HTTPException(status_code=400, detail="provide an XML file in the file form field")
    try:
        result = ingest_xml(upload.filename or "", await upload.read())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    payload = result.to_dict()
    payload["agent"] = "XML Ingestion"
    payload["download_url"] = f"/api/ingested/{result.output_filename}"
    return JSONResponse(payload, status_code=201)


async def download_ingested(request: Request) -> FileResponse:
    try:
        file_path = get_ingested_file(request.path_params["filename"])
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="ingested file not found") from error
    return FileResponse(file_path, media_type="text/csv", filename=file_path.name)


async def home(_: Request) -> FileResponse:
    return FileResponse(UI_PAGE, media_type="text/html")


app = Starlette(routes=[
    Route("/", home),
    Route("/health", health),
    Route("/api/demo/intake", demo_intake, methods=["POST"]),
    Route("/api/chat", chat, methods=["POST"]),
    Route("/api/ingest-chat", ingest_chat, methods=["POST"]),
    Route("/api/files/ingest", upload_and_ingest, methods=["POST"]),
    Route("/api/xml/ingest", upload_xml_and_ingest, methods=["POST"]),
    Route("/api/ingested/{filename}", download_ingested),
    Route("/api/configs/{filename}", serve_config),
    Route("/api/notebooks/{filename}", serve_notebook),
])

