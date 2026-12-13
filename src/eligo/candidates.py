"""Part 3 step 6: a Chroma index of the slice's SNOMED CT names, and lookup_candidates(term, k).

Given a condition term from a rule ("heart failure"), lookup_candidates returns up to k candidate SNOMED
CT codes from the ontology slice. It only suggests: a person approves every mapping row (step 7), and
the LLM never decides. Candidates come only from the slice (codes Synthea can generate and their
ancestors), so every candidate is a code that a patient code can satisfy.

How a lookup works:
    1. exact: slice codes with an English SNOMED CT name equal to the term (case and spaces ignored);
    2. nearest: Chroma's nearest names by embedding distance, to fill up to k distinct codes.

What is indexed: every English, not suppressed SNOMED CT name (all term types) of every slice code,
read from MRCONSO.RRF (SHA-256 checked against params.yaml while reading). One Chroma document per
(code, name). The embedding model is pinned by name in params.yaml (ontology.embedding_model; Chroma's
ONNX all-MiniLM-L6-v2, downloaded once to the Chroma cache on first use). Tests and --fixture use a
small fixed embedding instead (HashEmbedding), so they need no model and no network.

Writes to ontology.build_dir (local only: names come from licensed UMLS content):
    chroma/                     the persistent Chroma index (ontology.chroma_dir)
    candidates_terms.csv        top-k candidates for every condition term in reports/mapping_coverage.csv
    candidates_summary.json     counts, and whether each conditions_v1.csv code is among its term's candidates

Usage (from the repo root; run ontology.py first):
    python src/eligo/candidates.py
    python src/eligo/candidates.py --fixture    # tests/fixtures/umls and tests/fixtures/out/ontology
"""

import csv
import hashlib
import json
import math
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.ontology import MRCONSO_FIELDS, SNOMED, BuildError, read_rrf  # noqa: E402

COLLECTION = "slice_names"


def normalize(text):
    return re.sub(r"\s+", " ", text.strip().lower())


class HashEmbedding:
    """A fixed, deterministic embedding for tests and --fixture: hashed character trigrams, 64 numbers,
    length 1. Similar spellings get close vectors. Not a language model; never used for the real index."""

    def __init__(self, dims=64):
        self.dims = dims

    def __call__(self, input):
        out = []
        for text in input:
            v = [0.0] * self.dims
            t = f"  {normalize(text)}  "
            for i in range(len(t) - 2):
                h = int(hashlib.md5(t[i:i + 3].encode("utf-8")).hexdigest(), 16)
                v[h % self.dims] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out

    @staticmethod
    def name():
        return "eligo_hash_embedding"

    def embed_query(self, input):
        return self(input)

    def embed_documents(self, input):
        return self(input)

    def is_legacy(self):
        return False

    def get_config(self):
        return {"dims": self.dims}

    @staticmethod
    def build_from_config(config):
        return HashEmbedding(config.get("dims", 64))

    def default_space(self):
        return "cosine"

    def supported_spaces(self):
        return ["cosine"]


def model_embedding(model_name):
    from chromadb.utils import embedding_functions as ef
    if model_name != "all-MiniLM-L6-v2":
        raise BuildError(f"embedding model {model_name} is not supported; expected all-MiniLM-L6-v2")
    return ef.ONNXMiniLM_L6_V2()


def slice_names(mrconso_path, slice_codes):
    """[(code, name)] for every English, not suppressed SNOMED CT name of a slice code (unique per code)."""
    seen, names = set(), []
    # CUI LAT TS LUI STT SUI ISPREF AUI SAUI SCUI SDUI SAB TTY CODE STR SRL SUPPRESS CVF
    for c in read_rrf(mrconso_path, MRCONSO_FIELDS):
        if c[1] == "ENG" and c[11] == SNOMED and c[16] == "N" and c[9] in slice_codes:
            key = (c[9], normalize(c[14]))
            if key not in seen:
                seen.add(key)
                names.append((c[9], c[14]))
    return names


def build_index(chroma_dir, names, concepts, embedding):
    import chromadb
    from chromadb.config import Settings
    if chroma_dir.exists():
        shutil.rmtree(chroma_dir)                      # rebuilt from scratch every time: no stale entries
    client = chromadb.PersistentClient(path=str(chroma_dir), settings=Settings(anonymized_telemetry=False))
    col = client.create_collection(COLLECTION, embedding_function=embedding, metadata={"hnsw:space": "cosine"})
    for start in range(0, len(names), 1000):
        batch = names[start:start + 1000]
        col.add(ids=[f"{code}:{start + i}" for i, (code, _) in enumerate(batch)],
                documents=[name for _, name in batch],
                metadatas=[{"snomed_code": code, "synthea": concepts[code]["synthea"],
                            "active": concepts[code]["active"]} for code, _ in batch])
    return col


def lookup_candidates(term, collection, concepts, exact_index, k=10):
    """Up to k distinct candidate codes for a term: exact name matches first, then nearest names."""
    out, seen = [], set()
    for code in sorted(exact_index.get(normalize(term), ())):
        out.append({"snomed_code": code, "method": "exact", "matched_name": term, "distance": 0.0})
        seen.add(code)
    if len(out) < k and collection.count():
        res = collection.query(query_texts=[term], n_results=min(collection.count(), k * 5))
        for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            code = meta["snomed_code"]
            if code in seen:
                continue
            seen.add(code)
            out.append({"snomed_code": code, "method": "nearest", "matched_name": doc,
                        "distance": round(float(dist), 4)})
            if len(out) == k:
                break
    for rank, r in enumerate(out[:k], start=1):
        r["rank"] = rank
        r["name"] = concepts[r["snomed_code"]]["name"]
        r["synthea"] = concepts[r["snomed_code"]]["synthea"]
        r["active"] = concepts[r["snomed_code"]]["active"]
    return out[:k]


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto, pp = params["ontology"], params["patients"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    k = int(onto.get("candidates_k", 10))

    if fixture:
        meta, build_dir = fx / "umls" / "META", fx / "out" / "ontology"
        chroma_dir = build_dir / "chroma"
        terms_csv, mapping_csv = fx / "umls" / "terms.csv", fx / "umls" / "conditions_mapping.csv"
        embedding, expected_sha = HashEmbedding(), None
    else:
        meta, build_dir = REPO_ROOT / onto["meta_dir"], REPO_ROOT / onto["build_dir"]
        chroma_dir = REPO_ROOT / onto["chroma_dir"]
        terms_csv, mapping_csv = REPO_ROOT / "reports" / "mapping_coverage.csv", REPO_ROOT / pp["conditions_mapping"]
        embedding, expected_sha = None, onto["files_sha256"]["MRCONSO.RRF"]
    if not (build_dir / "slice_concepts.csv").exists():
        sys.exit(f"STOP: {build_dir / 'slice_concepts.csv'} not found. Run src/eligo/ontology.py first.")

    concepts = {r["snomed_code"]: r for r in _read(build_dir / "slice_concepts.csv")}
    try:
        print("Reading MRCONSO.RRF for the slice's names ...", flush=True)
        names = slice_names(meta / "MRCONSO.RRF", set(concepts))
        if expected_sha and read_rrf.last_sha256 != expected_sha:
            raise BuildError(f"MRCONSO.RRF SHA-256 {read_rrf.last_sha256} is not ontology.files_sha256")
        if embedding is None:
            embedding = model_embedding(onto["embedding_model"])
    except BuildError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    exact_index = {}
    for code, name in names:
        exact_index.setdefault(normalize(name), set()).add(code)
    print(f"Indexing {len(names)} names of {len(concepts)} codes ...", flush=True)
    col = build_index(chroma_dir, names, concepts, embedding)

    terms = sorted({normalize(r["rule_term"]) for r in _read(terms_csv)})
    rows = []
    for term in terms:
        for c in lookup_candidates(term, col, concepts, exact_index, k):
            rows.append({"rule_term": term, **{key: c[key] for key in
                         ("rank", "snomed_code", "name", "method", "matched_name", "distance", "synthea", "active")}})
    with open(build_dir / "candidates_terms.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rule_term", "rank", "snomed_code", "name", "method", "matched_name",
                                          "distance", "synthea", "active"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    cands = {}
    for r in rows:
        cands.setdefault(r["rule_term"], set()).add(r["snomed_code"])
    v1 = [(normalize(r["rule_term"]), r["snomed_code"].strip()) for r in _read(mapping_csv)]
    found = [(t, c) for t, c in v1 if c in cands.get(t, set())]
    summary = {
        "fixture": fixture,
        "embedding": "HashEmbedding (fixed, tests only)" if fixture else onto["embedding_model"],
        "k": k,
        "slice_codes": len(concepts),
        "names_indexed": len(names),
        "terms": len(terms),
        "terms_with_exact_match": sum(1 for t in terms if normalize(t) in exact_index),
        "v1_rows": len(v1),
        "v1_rows_with_code_in_candidates": len(found),
        "v1_rows_not_found": [f"{t} -> {c}" for t, c in v1 if (t, c) not in found],
        "written": (build_dir / "candidates_terms.csv").relative_to(REPO_ROOT).as_posix(),
    }
    (build_dir / "candidates_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8",
                                                       newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
