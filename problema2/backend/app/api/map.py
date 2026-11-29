"""Map page endpoints: the choropleth and the detail panel."""

from fastapi import APIRouter

from app.api.deps import Connection, PeriodDep, ScopeDep, StoresDep
from app.schemas import MapResponse, Measure, SummaryResponse
from app.services import map as map_service

router = APIRouter(tags=["map"])


@router.get("/map")
def read_map(
    conn: Connection, stores: StoresDep, period: PeriodDep, measure: Measure = "revenue"
) -> MapResponse:
    return map_service.build_map(conn, tuple(stores), period, measure)


@router.get("/summary")
def read_summary(
    conn: Connection, scope: ScopeDep, period: PeriodDep, measure: Measure = "revenue"
) -> SummaryResponse:
    return map_service.build_summary(conn, scope, period, measure)
