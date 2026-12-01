"""Farmacia Lumen dashboard API."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analyses, assistant, charts, customers, map, meta
from app.config import DEV_ORIGINS

# The app's own log lines (the assistant's cost and token counts among them) next to uvicorn's.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")

app = FastAPI(title="Farmacia Lumen API", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=list(DEV_ORIGINS), allow_methods=["GET", "POST"], allow_headers=["*"]
)

for router in (meta.router, map.router, charts.router, customers.router, analyses.router, assistant.router):
    app.include_router(router, prefix="/api")
