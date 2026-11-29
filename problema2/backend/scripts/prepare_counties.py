"""Extract the Romanian counties from Natural Earth and write the map file the frontend draws.

Source: Natural Earth 1:10m "Admin 1 - States, Provinces" (public domain),
https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_10m_admin_1_states_provinces.geojson

Run from problema2/backend:
    python -m scripts.prepare_counties <path to the downloaded geojson>
"""

import json
import sys
from pathlib import Path

from app.config import PROJECT_DIR
from app.domain.rules import slugify

OUTPUT_PATH = PROJECT_DIR / "frontend" / "src" / "assets" / "romania-counties.json"
COORDINATE_DECIMALS = 3  # about 100 m, plenty for a country-level map

# Natural Earth uses the English name for the capital; the database uses the Romanian one.
NAME_OVERRIDES = {"Bucharest": "București"}

# Natural Earth drops most Romanian diacritics ("Timis"). Correct names by slug,
# spelled like the database (comma-below ș and ț).
ROMANIAN_NAMES = {
    "arges": "Argeș",
    "bacau": "Bacău",
    "bistrita-nasaud": "Bistrița-Năsăud",
    "botosani": "Botoșani",
    "braila": "Brăila",
    "brasov": "Brașov",
    "buzau": "Buzău",
    "calarasi": "Călărași",
    "caras-severin": "Caraș-Severin",
    "constanta": "Constanța",
    "dambovita": "Dâmbovița",
    "galati": "Galați",
    "ialomita": "Ialomița",
    "iasi": "Iași",
    "maramures": "Maramureș",
    "mehedinti": "Mehedinți",
    "mures": "Mureș",
    "neamt": "Neamț",
    "salaj": "Sălaj",
    "timis": "Timiș",
    "valcea": "Vâlcea",
}


def round_ring(ring: list[list[float]]) -> list[list[float]]:
    """Round coordinates and drop points that collapse onto the previous one."""
    rounded: list[list[float]] = []
    for lon, lat in ring:
        point = [round(lon, COORDINATE_DECIMALS), round(lat, COORDINATE_DECIMALS)]
        if not rounded or rounded[-1] != point:
            rounded.append(point)
    return rounded


def simplify_geometry(geometry: dict) -> dict:
    if geometry["type"] == "Polygon":
        return {"type": "Polygon", "coordinates": [round_ring(ring) for ring in geometry["coordinates"]]}
    polygons = [[round_ring(ring) for ring in polygon] for polygon in geometry["coordinates"]]
    return {"type": "MultiPolygon", "coordinates": polygons}


def county_feature(feature: dict) -> dict:
    name = NAME_OVERRIDES.get(feature["properties"]["name"], feature["properties"]["name"])
    slug = slugify(name)
    return {
        "type": "Feature",
        "properties": {"slug": slug, "name": ROMANIAN_NAMES.get(slug, name)},
        "geometry": simplify_geometry(feature["geometry"]),
    }


def main() -> None:
    source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    counties = [county_feature(f) for f in source["features"] if f["properties"]["iso_a2"] == "RO"]
    counties.sort(key=lambda f: f["properties"]["slug"])
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    collection = {"type": "FeatureCollection", "features": counties}
    OUTPUT_PATH.write_text(
        json.dumps(collection, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"{len(counties)} counties written to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
