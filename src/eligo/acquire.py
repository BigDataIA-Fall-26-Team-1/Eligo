"""Part 1: download every study from the ClinicalTrials.gov API v2.

Saves each API page exactly as received, plus the stats endpoint captured at
the start of the run, then writes reports/manifest.json with counts and hashes.

Usage (from the repo root):
    python src/eligo/acquire.py                       # new snapshot
    python src/eligo/acquire.py --resume <snapshot>   # continue a stopped run
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[2]  # src/eligo/acquire.py -> repo root
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params as load_settings, parse_args  # noqa: E402
RETRY_STATUS = {429, 500, 502, 503, 504}


def load_params(fixture=False):
    params = load_settings(fixture)
    ct = params["ctgov"]
    required = ["base_url", "user_agent", "page_size", "request_timeout_s",
                "max_retries", "request_delay_s"]
    missing = [k for k in required if ct.get(k) is None]
    if missing:
        sys.exit(f"params.yaml: ctgov keys not set: {missing}")
    return params


def utc_now():
    return datetime.now(timezone.utc)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_with_retries(session, url, query, ct):
    """GET with retries on timeouts, 429 and 5xx. Any other 4xx stops the run."""
    for attempt in range(ct["max_retries"] + 1):
        try:
            r = session.get(url, params=query, timeout=ct["request_timeout_s"])
        except (requests.Timeout, requests.ConnectionError) as e:
            reason = type(e).__name__
        else:
            if r.status_code == 200:
                return r
            if r.status_code not in RETRY_STATUS:
                sys.exit(f"HTTP {r.status_code} from {r.url} (not retried): {r.text[:300]}")
            reason = f"HTTP {r.status_code}"
        if attempt == ct["max_retries"]:
            sys.exit(f"Giving up after {attempt + 1} attempts: {reason}")
        wait = ct["request_delay_s"] * (2 ** (attempt + 1))
        print(f"  retry {attempt + 1}/{ct['max_retries']} after {reason}; waiting {wait:.1f}s")
        time.sleep(wait)


def read_page(path):
    """Return (study ids, nextPageToken, totalCount) from a saved page."""
    d = json.loads(path.read_bytes())
    ids = [s.get("protocolSection", {}).get("identificationModule", {}).get("nctId")
           for s in d.get("studies", [])]
    return ids, d.get("nextPageToken"), d.get("totalCount")


def main():
    args = parse_args(lambda ap: ap.add_argument("--resume", help="snapshot id to continue"))
    params = load_params(fixture=args.fixture)
    if params["data"]["use_fixture"]:
        print("Fixture mode: the fixture snapshot is committed in tests/fixtures/raw; nothing to download.")
        return
    
    ct = params["ctgov"]
    raw_root = REPO_ROOT / params["paths"]["raw"]
    reports = REPO_ROOT / params["paths"]["reports"]
    reports.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers["User-Agent"] = ct["user_agent"]
    base = ct["base_url"].rstrip("/")

    # 1. Snapshot folder (new, or resumed)
    if args.resume:
        snapshot_id = args.resume
        snap = raw_root / snapshot_id
        progress = json.loads((snap / "progress.json").read_text())
        started_at = progress["started_at"]
    else:
        start = utc_now()
        snapshot_id = start.strftime("%Y%m%dT%H%MZ")
        snap = raw_root / snapshot_id
        snap.mkdir(parents=True, exist_ok=False)
        started_at = start.isoformat()
        # 2. Stats endpoint first: the count captured at the same moment
        r = get_with_retries(session, f"{base}/stats/size", {}, ct)
        (snap / "stats_size.json").write_bytes(r.content)
        progress = {"snapshot_id": snapshot_id, "started_at": started_at,
                    "pages_done": 0, "next_token": None, "finished": False}
        (snap / "progress.json").write_text(json.dumps(progress, indent=2))

    # 3. Page through /studies. Only pageToken and countTotal change between pages.
    query_base = {"format": "json", "pageSize": ct["page_size"]}
    max_pages = ct.get("max_pages")
    pages_done, token = progress["pages_done"], progress["next_token"]

    while not progress["finished"]:
        if max_pages is not None and pages_done >= max_pages:
            print(f"Stopped at max_pages={max_pages} (test run).")
            break
        query = dict(query_base)
        if pages_done == 0:
            query["countTotal"] = "true"
        else:
            query["pageToken"] = token
        r = get_with_retries(session, f"{base}/studies", query, ct)
        page_file = snap / f"page_{pages_done + 1:04d}.json"
        page_file.write_bytes(r.content)  # raw bytes, never re-dumped
        _, token, _ = read_page(page_file)
        pages_done += 1
        progress.update(pages_done=pages_done, next_token=token, finished=token is None)
        (snap / "progress.json").write_text(json.dumps(progress, indent=2))
        print(f"page {pages_done}: saved {page_file.name}")
        if token is not None:
            time.sleep(ct["request_delay_s"])

    # 4. Manifest: counts and hashes, rebuilt from the saved files
    pages = sorted(snap.glob("page_*.json"))
    all_ids, per_page, total_count = [], [], None
    for p in pages:
        ids, _, tc = read_page(p)
        all_ids.extend(ids)
        per_page.append(len(ids))
        if p.name == "page_0001.json":
            total_count = tc
    files = [{"name": f.name, "bytes": f.stat().st_size, "sha256": sha256_of(f)}
             for f in sorted(snap.iterdir()) if f.name != "progress.json"]
    stats_total = json.loads((snap / "stats_size.json").read_bytes()).get("totalStudies")
    unique = len(set(i for i in all_ids if i))
    manifest = {
        "snapshot_id": snapshot_id,
        "started_at": started_at,
        "finished_at": utc_now().isoformat(),
        "complete": progress["finished"],
        "base_url": base,
        "query": query_base,
        "user_agent": ct["user_agent"],
        "pages": len(pages),
        "studies_per_page": per_page,
        "studies_total": len(all_ids),
        "studies_unique_nct_ids": unique,
        "duplicate_nct_ids": len(all_ids) - unique,
        "missing_nct_ids": sum(1 for i in all_ids if not i),
        "total_count_first_page": total_count,
        "stats_total_studies": stats_total,
        "bytes_total": sum(f["bytes"] for f in files),
        "files": files,
    }
    (reports / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Manifest written: {manifest['pages']} pages, {manifest['studies_total']} studies, "
          f"{manifest['duplicate_nct_ids']} duplicates, complete={manifest['complete']}")


if __name__ == "__main__":
    main()
