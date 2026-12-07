"""Download raw CSVs from the CMS Provider Data Catalog.

Each download is recorded in `data/raw/manifest.json` with its source URL, the
catalog's `modified` date, a SHA-256 checksum and the row count. A rerun skips
any dataset whose catalog `modified` date hasn't changed, so the pipeline is
cheap to run repeatedly and every file can be traced to its source release.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from readmissions.config import DATASETS, METASTORE_URL, RAW_DIR, Dataset

log = logging.getLogger(__name__)
TIMEOUT = 60


def make_session() -> requests.Session:
    """HTTP session that retries transient failures (429/5xx) with exponential backoff."""
    retry = Retry(total=5, backoff_factor=1.0, status_forcelist=[429, 500, 502, 503, 504])
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    # CMS blocks unfamiliar user agents (403), so keep the requests default.
    return session


def resolve_download(session: requests.Session, dataset: Dataset) -> tuple[str, str]:
    """Return (csv_url, modified_date) for the dataset's current release."""
    resp = session.get(METASTORE_URL.format(id=dataset.cms_id), timeout=TIMEOUT)
    resp.raise_for_status()
    meta = resp.json()
    for dist in meta.get("distribution", []):
        url = dist.get("downloadURL", "")
        if url.lower().endswith(".csv"):
            return url, meta.get("modified", "unknown")
    raise ValueError(f"No CSV distribution listed for {dataset.cms_id}")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_manifest(raw_dir: Path) -> dict:
    path = raw_dir / "manifest.json"
    return json.loads(path.read_text()) if path.exists() else {}


def download_dataset(
    session: requests.Session, dataset: Dataset, raw_dir: Path = RAW_DIR, refresh: bool = False
) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / f"{dataset.key}.csv"
    manifest = _load_manifest(raw_dir)
    url, modified = resolve_download(session, dataset)

    cached = manifest.get(dataset.key, {})
    if not refresh and dest.exists() and cached.get("modified") == modified:
        log.info("%s is up to date (modified %s); skipping download", dataset.key, modified)
        return dest

    log.info("Downloading %s from %s", dataset.title, url)
    tmp = dest.with_suffix(".part")
    with session.get(url, stream=True, timeout=TIMEOUT) as resp:
        resp.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)  # atomic: a failed download never leaves a half-written CSV behind

    with dest.open("rb") as f:
        rows = max(sum(1 for _ in f) - 1, 0)
    manifest[dataset.key] = {
        "cms_id": dataset.cms_id,
        "title": dataset.title,
        "url": url,
        "modified": modified,
        "sha256": _sha256(dest),
        "rows": rows,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (raw_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return dest


def extract_all(raw_dir: Path = RAW_DIR, refresh: bool = False) -> dict[str, Path]:
    session = make_session()
    return {key: download_dataset(session, ds, raw_dir, refresh) for key, ds in DATASETS.items()}
