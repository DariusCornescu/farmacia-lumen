"""Farmacia Lumen dashboard API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analyses, charts, customers, map, meta
from app.config import DEV_ORIGINS

app = FastAPI(title="Farmacia Lumen API", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=list(DEV_ORIGINS), allow_methods=["GET"], allow_headers=["*"]
)

for router in (meta.router, map.router, charts.router, customers.router, analyses.router):
    app.include_router(router, prefix="/api")
