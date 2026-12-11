"""Extract: Cadastre INSPIRE buildings of every municipality of Asturias.

Walks the Atom feeds (top feed -> territorial office feeds -> one zip per
municipality), downloads the 78 zips (~134 MB) and writes an index table with
the Cadastre code, the INE code, the CRS and the local file of each one.
The zips are kept as served (GML inside, each municipality in its own UTM CRS).

Run: pixi run python -m src.ingest.catastro
"""

import logging
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pandas as pd
import requests

from src import config
from src.ingest.common import download_file, file_date

log = logging.getLogger(__name__)

ATOM = {"atom": "http://www.w3.org/2005/Atom"}


def read_feed(url: str) -> ET.Element:
    """Download an Atom feed and return its root element."""
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return ET.fromstring(r.content)


def office_feeds() -> list[str]:
    """URLs of the territorial office feeds covering Asturias."""
    feeds = []
    for entry in read_feed(config.CATASTRO_BU_ATOM_URL).findall("atom:entry", ATOM):
        title = entry.find("atom:title", ATOM).text.strip()  # "Territorial office 33 Oviedo"
        if title.split()[2] in config.CATASTRO_OFFICES:
            feeds.append(entry.find("atom:link", ATOM).get("href"))
    if len(feeds) != len(config.CATASTRO_OFFICES):
        raise ValueError(f"Expected {len(config.CATASTRO_OFFICES)} office feeds, found {len(feeds)}")
    return feeds


def to_ine(cadastre_code: str) -> str:
    """INE municipality code for a Cadastre code."""
    return config.CATASTRO_TO_INE_EXCEPTIONS.get(cadastre_code, "33" + cadastre_code[-3:])


def list_municipalities() -> pd.DataFrame:
    """One row per municipality: Cadastre and INE codes, name, CRS and zip URL."""
    rows = []
    for feed in office_feeds():
        for entry in read_feed(feed).findall("atom:entry", ATOM):
            # title: " 33034-VALDES buildings"
            code, name = entry.find("atom:title", ATOM).text.strip().removesuffix(" buildings").split("-", 1)
            crs = entry.find("atom:category", ATOM).get("term").rsplit("/", 1)[-1]
            rows.append({"cadastre_code": code, "ine_code": to_ine(code), "name": name,
                         "crs": f"EPSG:{crs}", "url": entry.find("atom:link", ATOM).get("href")})
    munis = pd.DataFrame(rows)

    # Completeness and a one-to-one code table
    if len(munis) != config.ASTURIAS_N_MUNICIPALITIES:
        raise ValueError(f"{len(munis)} municipalities in the feeds, expected {config.ASTURIAS_N_MUNICIPALITIES}")
    if munis["ine_code"].duplicated().any() or munis["cadastre_code"].duplicated().any():
        raise ValueError("Duplicated municipality codes")
    return munis


def download_zip(url: str, dest: Path) -> Path:
    """Download a zip and check it really is one.

    The Cadastre server answers HTTP 200 with an HTML page for missing files,
    so a successful request is not enough.
    """
    download_file(url, dest)
    if not zipfile.is_zipfile(dest):
        dest.unlink()
        raise ValueError(f"Not a zip file: {url}")
    return dest


def download_catastro_buildings() -> Path:
    """Download the buildings zip of every municipality and write the index table.

    Returns the path of the index table (CSV).
    """
    munis = list_municipalities()
    log.info("%d municipalities in offices %s", len(munis), ", ".join(config.CATASTRO_OFFICES))

    files, dates = [], []
    for row in munis.itertuples():
        dest = config.CATASTRO_DIR / Path(row.url).name  # A.ES.SDGC.BU.<code>.zip
        download_zip(row.url, dest)
        files.append(dest.relative_to(config.ROOT_DIR).as_posix())
        dates.append(file_date(dest))
    munis["file"] = files
    munis["downloaded_at"] = dates

    out = config.CATASTRO_INDEX_FILE
    munis.to_csv(out, index=False)
    log.info("Saved index of %d municipalities to %s (%s)", len(munis), out,
             munis["crs"].value_counts().to_dict())
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    download_catastro_buildings()
