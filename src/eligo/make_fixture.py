"""Build the committed test fixture: a tiny snapshot of real trials.

Picks the trials named as examples in the cleaning log, copies each one's exact
record from the raw snapshot (located via trials.source_page / source_index),
and writes a fixture snapshot plus a manifest in the same format acquire.py uses.

Usage (from the repo root, after the real pipeline has run):
    python src/eligo/make_fixture.py
"""

import json
import sys
from pathlib import Path

import duckdb
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.acquire import read_page, sha256_of  # noqa: E402

FIXTURE_IDS = ["NCT03183115", "NCT05367635", "NCT07060235", "NCT05893030",
               "NCT06610045", "NCT00052104", "NCT07584135"]
FIXTURE_SNAPSHOT = "FIXTURE"


def main():
    params = yaml.safe_load((REPO_ROOT / "params.yaml").read_text())
    fx = yaml.safe_load((REPO_ROOT / "params_fixture.yaml").read_text())
    reports = REPO_ROOT / params["paths"]["reports"]
    snap = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    raw = REPO_ROOT / params["paths"]["raw"] / snap
    trials = REPO_ROOT / params["paths"]["flat"] / snap / "trials.parquet"

    where = ", ".join(f"'{i}'" for i in FIXTURE_IDS)
    found = duckdb.connect().execute(
        f"SELECT nct_id, source_page, source_index FROM read_parquet('{trials}') "
        f"WHERE nct_id IN ({where}) ORDER BY nct_id").fetchall()
    missing = set(FIXTURE_IDS) - {r[0] for r in found}
    if missing:
        sys.exit(f"Not in snapshot {snap}: {sorted(missing)}")

    studies = []
    for nct, page, idx in found:
        study = json.loads((raw / page).read_bytes())["studies"][idx]
        assert study["protocolSection"]["identificationModule"]["nctId"] == nct
        studies.append(study)

    out = REPO_ROOT / fx["paths"]["raw"] / FIXTURE_SNAPSHOT
    out.mkdir(parents=True, exist_ok=True)
    page_file = out / "page_0001.json"
    page_file.write_text(json.dumps({"studies": studies, "totalCount": len(studies)}, indent=1))
    (out / "stats_size.json").write_text(json.dumps({"totalStudies": len(studies)}))

    ids, _, total = read_page(page_file)
    files = [{"name": f.name, "bytes": f.stat().st_size, "sha256": sha256_of(f)}
             for f in sorted(out.iterdir())]
    manifest = {
        "snapshot_id": FIXTURE_SNAPSHOT,
        "source_snapshot": snap,
        "complete": True,
        "pages": 1,
        "studies_per_page": [len(ids)],
        "studies_total": len(ids),
        "studies_unique_nct_ids": len(set(ids)),
        "duplicate_nct_ids": len(ids) - len(set(ids)),
        "missing_nct_ids": sum(1 for i in ids if not i),
        "total_count_first_page": total,
        "stats_total_studies": len(studies),
        "bytes_total": sum(f["bytes"] for f in files),
        "files": files,
    }
    fx_reports = REPO_ROOT / fx["paths"]["reports"]
    fx_reports.mkdir(parents=True, exist_ok=True)
    (fx_reports / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Fixture: {len(studies)} trials from snapshot {snap}, {manifest['bytes_total']:,} bytes")


if __name__ == "__main__":
    main()
