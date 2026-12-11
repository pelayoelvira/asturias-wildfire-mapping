# Wildfire mapping in Asturias (2017–2025)

> Master's project for the subject *Obtención y transformación de información geoespacial* (UPM, 2026-27).
> **Status:** work in progress.

## Goal

1. Inventory the wildfires in Asturias (Spain) between 2017 and 2025 larger than 30 ha.
2. Estimate burn severity (dNBR) of the large wildfires (> 500 ha) with Sentinel-2.
3. Quantify, per municipality (*concejo*), the buildings exposed to fire (inside or within 100 m
   of the burnt perimeter), distinguishing dwellings.

## Data sources

| Data | Source |
|---|---|
| Burnt area perimeters | EFFIS (Copernicus) |
| Imagery | Sentinel-2 L2A via STAC (Earth Search, AWS) |
| Municipal boundaries | IGN (OGC API Features) |
| Buildings | Spanish Cadastre, INSPIRE Buildings (Atom feed) |

## Technologies

- **Acquisition:** Atom feeds, REST APIs, STAC
- **Processing:** GeoPandas, Xarray, Dask
- **Storage:** GeoParquet + DuckDB
- **ETL orchestration:** Apache Airflow
- **Publication:** OGC API – Features (pygeoapi) and a QGIS plugin in Python

## Repository structure

```
├── notebooks/     # exploration and figures
├── src/           # pipeline modules (ingest, transform, storage, exposure, raster)
├── dags/          # Apache Airflow DAG
├── pygeoapi/      # OGC API configuration
├── qgis_plugin/   # QGIS plugin
└── docs/          # figures and documentation
```

## Author

Pelayo Elvira Sánchez
