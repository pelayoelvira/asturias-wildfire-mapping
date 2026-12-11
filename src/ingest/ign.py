"""Extract: municipal boundaries of Asturias from the IGN OGC API Features.

The filter (Asturias, municipal level) is applied by the server and the pages
are followed through the "next" links. Geometries are kept as served (CRS84).

Run: pixi run python -m src.ingest.ign
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import requests

from src import config

log = logging.getLogger(__name__)


def fetch_pages(url: str, params: dict) -> tuple[list[dict], int | None]:
    """Get every feature of an OGC API items request, following "next" links.

    Returns the features and the `numberMatched` announced by the server.
    """
    features, matched = [], None
    while url:
        r = requests.get(url, params=params, headers={"Accept": "application/geo+json"},
                         timeout=120)
        r.raise_for_status()
        page = r.json()
        features += page["features"]
        matched = page.get("numberMatched", matched)
        log.info("Page with %d features (%d of %s)", page.get("numberReturned", 0),
                 len(features), matched)
        url = next((link["href"] for link in page.get("links", []) if link["rel"] == "next"), None)
        params = None  # the "next" link already carries the query parameters
    return features, matched


def fetch_ign_municipalities() -> Path:
    """Download the municipalities of Asturias and save them as GeoParquet (CRS84).

    Returns the path of the GeoParquet file.
    """
    url = f"{config.IGN_OGC_API_URL}collections/{config.IGN_COLLECTION}/items"
    params = {"f": "json", "limit": config.IGN_PAGE_LIMIT, **config.IGN_ASTURIAS_FILTER}
    features, matched = fetch_pages(url, params)

    # Completeness: all pages read, and the expected number of municipalities
    if len(features) != matched or len(features) != config.ASTURIAS_N_MUNICIPALITIES:
        raise ValueError(f"Got {len(features)} features, server matched {matched}, "
                         f"expected {config.ASTURIAS_N_MUNICIPALITIES}")

    # OGC API serves CRS84 by default (lon/lat order, same datum as EPSG:4326)
    munis = gpd.GeoDataFrame.from_features(features, crs="OGC:CRS84")
    munis.insert(0, "id", [f["id"] for f in features])

    # The server filter must have worked: one Asturias municipality per row
    for field, value in config.IGN_ASTURIAS_FILTER.items():
        if not (munis[field] == value).all():
            raise ValueError(f"Unexpected values in {field}")
    if munis["nationalcode"].duplicated().any():
        raise ValueError("Duplicated municipality codes")

    downloaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    munis.attrs.update({"source_url": url, "source_filter": str(config.IGN_ASTURIAS_FILTER),
                        "source_downloaded_at": downloaded_at})

    out = config.IGN_MUNICIPALITIES_FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    munis.to_parquet(out)
    log.info("Saved %d municipalities to %s (%s, downloaded %s)",
             len(munis), out, munis.crs.to_string(), downloaded_at)
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    fetch_ign_municipalities()
