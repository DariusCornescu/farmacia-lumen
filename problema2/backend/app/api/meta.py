"""Lists the frontend needs to build its selectors."""

from fastapi import APIRouter

from app.api.deps import Connection, StoresDep
from app.config import DATA_END, DATA_START, DEFAULT_PERIOD, PERIOD_OPTIONS
from app.domain.periods import all_months, resolve_period
from app.repositories.products import main_categories
from app.schemas import CountyMeta, Meta, NamedRef, StoreMeta
from app.services.common import group_by_county, period_info

router = APIRouter(tags=["meta"])


@router.get("/meta")
def read_meta(conn: Connection, stores: StoresDep) -> Meta:
    counties = [
        CountyMeta(slug=slug, name=group[0].county, store_count=len(group))
        for slug, group in group_by_county(tuple(stores)).items()
    ]
    return Meta(
        data_start=DATA_START.isoformat(),
        data_end=DATA_END.isoformat(),
        months=list(all_months()),
        periods=[period_info(resolve_period(length)) for length in PERIOD_OPTIONS],
        default_period=DEFAULT_PERIOD,
        counties=counties,
        stores=[
            StoreMeta(slug=s.slug, name=s.name, city=s.city, county_slug=s.county_slug, status=s.status)
            for s in stores
        ],
        categories=[NamedRef(slug=c.slug, name=c.name) for c in main_categories(conn)],
    )
