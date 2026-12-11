"""Extract: EFFIS burnt area perimeters.

Downloads the full European archive and keeps the perimeters in the Asturias
bounding box, without transforming them (all original fields, EPSG:4326, all
years).

Run: pixi run python -m src.ingest.effis
"""

import logging
from pathlib import Path

import pyogrio

from src import config
from src.ingest.common import download_file, file_date

log = logging.getLogger(__name__)


def download_effis(force: bool = False) -> Path:
    """Download the EFFIS archive (~263 MB) and return the path of the zip."""
    return download_file(config.EFFIS_URL, config.EFFIS_ZIP, force=force)


def extract_effis_bbox(zip_path: Path) -> Path:
    """Keep the perimeters inside the Asturias bbox and save them as GeoParquet.

    Returns the path of the GeoParquet file.
    """
    # GDAL reads the shapefile inside the zip, no need to extract it
    shp = f"/vsizip/{zip_path}/{config.EFFIS_SHP_IN_ZIP}"

    # The bbox filter is in EPSG:4326: check the layer uses the same CRS first
    info = pyogrio.read_info(shp)
    if info["crs"] != config.CRS_STORAGE:
        raise ValueError(f"EFFIS CRS is {info['crs']}, expected {config.CRS_STORAGE}")
    log.info("EFFIS layer: %s, %d perimeters in Europe", info["crs"], info["features"])

    fires = pyogrio.read_dataframe(shp, bbox=config.ASTURIAS_BBOX)
    if fires.empty:
        raise ValueError("No EFFIS perimeters in the Asturias bbox")

    # Provenance stored in the GeoParquet metadata (pandas attrs are kept on read)
    downloaded_at = file_date(zip_path)
    fires.attrs.update({"source_url": config.EFFIS_URL, "source_downloaded_at": downloaded_at})

    out = config.EFFIS_BBOX_FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    fires.to_parquet(out)
    log.info("Saved %d perimeters in the bbox to %s (source downloaded %s)",
             len(fires), out, downloaded_at)
    return out



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    extract_effis_bbox(download_effis())
