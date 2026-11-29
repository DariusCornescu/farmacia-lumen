"""Customers page endpoints. The scope is the whole network or one county."""

from fastapi import APIRouter

from app.api.deps import Connection, CountyScopeDep, PeriodDep, StoresDep
from app.schemas import (
    AgeByCounty,
    AgeCategoryMix,
    AgeGroups,
    CardSplit,
    CustomerSummary,
    Enrollments,
    InactiveMembers,
)
from app.services import customer_activity
from app.services import customers as customers_service

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("/summary")
def summary(conn: Connection, scope: CountyScopeDep, period: PeriodDep) -> CustomerSummary:
    return customers_service.customer_summary(conn, scope, period)


@router.get("/age-groups")
def age_groups(conn: Connection, scope: CountyScopeDep) -> AgeGroups:
    return customers_service.age_groups(conn, scope)


@router.get("/age-category-mix")
def age_category_mix(conn: Connection, scope: CountyScopeDep, period: PeriodDep) -> AgeCategoryMix:
    return customers_service.age_category_mix(conn, scope, period)


@router.get("/age-by-county")
def age_by_county(conn: Connection, stores: StoresDep) -> AgeByCounty:
    return customers_service.age_by_county(conn, tuple(stores))


@router.get("/inactive")
def inactive(conn: Connection, scope: CountyScopeDep, network: StoresDep) -> InactiveMembers:
    """Members with no purchase in the last 90 days of the data; does not depend on the period."""
    return customer_activity.inactive_members(conn, scope, network)


@router.get("/card-split")
def card_split(conn: Connection, scope: CountyScopeDep, period: PeriodDep) -> CardSplit:
    return customer_activity.card_split(conn, scope, period)


@router.get("/enrollments")
def enrollments(conn: Connection, scope: CountyScopeDep, period: PeriodDep) -> Enrollments:
    return customer_activity.enrollments(conn, scope, period)
