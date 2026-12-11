"""Helpers shared by the ingest modules."""

import logging
from datetime import datetime, timezone
from pathlib import Path

import requests

log = logging.getLogger(__name__)


def download_file(url: str, dest: Path, force: bool = False) -> Path:
    """Download a file in streaming mode and return its path.

    The data is written to `<dest>.part` and renamed to `dest` only when the
    download has finished, so an interrupted download is never taken as valid.
    If `dest` already exists it is reused unless `force` is True.
    """
    if dest.exists() and not force:
        log.info("Already downloaded: %s (%s)", dest.name, file_date(dest))
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    log.info("Downloading %s", url)
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            # Content-Length counts the bytes on the wire: only comparable with the
            # file when the response is not compressed in transit (e.g. gzip)
            compressed = r.headers.get("Content-Encoding", "identity") != "identity"
            expected = 0 if compressed else int(r.headers.get("Content-Length", 0))
            with open(part, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):  # 1 MB
                    f.write(chunk)
        # The server announces the size: a shorter file means a cut connection
        if expected and part.stat().st_size != expected:
            raise IOError(f"Incomplete download: {part.stat().st_size} of {expected} bytes")
    except BaseException:
        part.unlink(missing_ok=True)
        raise

    part.replace(dest)
    log.info("Saved %s (%.1f MB)", dest, dest.stat().st_size / 1e6)
    return dest


def file_date(path: Path) -> str:
    """Last modification time of a file (UTC, ISO 8601).

    For a downloaded file this is the end of the download, since the .part file
    is renamed and keeps its modification time.
    """
    ts = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return ts.isoformat(timespec="seconds")
