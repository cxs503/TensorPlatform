"""Read only the pinned CUDA archive, keeping execution and accuracy failures separate."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from validate_matched import require


def load_file(path, expected):
    raw = path.read_bytes()
    digest = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(digest == expected, f"changed git blob {path}")
    return list(csv.DictReader(io.StringIO(raw.decode("utf8"), newline="")))


def review(rows, case, kind):
    require(rows and all(x["case"] == case for x in rows), case)
    data = [x for x in rows if x["device"] == "cuda" and x["dtype"] == "fp64"]
    primary = [x for x in data if x["kind"] == kind]
    size = max(int(x["size"]) for x in primary)
    group = [x for x in primary if int(x["size"]) == size]
    require(len(set(x["size_label"] for x in group)) == 1, "ambiguous maximum")
    ok = [x for x in group if x["status"] == "OK" and x["median_s"] and
          math.isfinite(float(x["median_s"])) and float(x["median_s"]) > 0]
    analytic = [x for x in ok if x["method"] in ("A1-opt", "A1-opt-c")]
    ad = [x for x in ok if x["cls"] == "ad" and not x["method"].startswith("A3")]
    failed = [x for x in group if x["status"] == "ERROR"]
    categories = set()
    for x in failed:
        if "storage" in x["note"]:
            categories.add("storage")
        elif "does not require grad" in x["note"]:
            categories.add("missing_grad")
        else:
            categories.add("other")
    return dict(case=case, primary=kind, size=size, paired=bool(analytic and ad),
                max_size_errors=sorted(categories),
                status_counts=collections.Counter(x["status"] for x in data),
                accuracy_failures=[{k: x[k] for k in ("kind", "size_label", "method", "rel_err")}
                                   for x in data if x["status"] == "FAIL_ACC"])


def audit(root):
    pins = json.loads(Path(__file__).with_name("archive_pins.json").read_text())
    cases = [f"C{i:02}" for i in range(1, 21)]
    require(sorted(pins["primary"]) == cases and len(pins["git_blobs"]) == 40, "coverage")
    out = {"source": pins["platform"], "files": 0, "raw_rows": 0}
    for lane in ("rtx3090", "a100"):
        reports = []
        for c in cases:
            key = f"{lane}/results/{c}/timings.csv"
            rows = load_file(root/key, pins["git_blobs"][key])
            reports.append(review(rows, c, pins["primary"][c]))
            out["files"] += 1
            out["raw_rows"] += len(rows)
        gaps = [x["case"] for x in reports if not x["paired"]]
        out[lane] = dict(gaps=gaps, reports=reports)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[2])
    p.add_argument("--require-complete", action="store_true", help="fail on a missing primary pair")
    a = p.parse_args()
    result = audit(a.root)
    print(json.dumps(result, indent=2, allow_nan=False))
    if a.require_complete and any(result[k]["gaps"] for k in ("a100", "rtx3090")):
        raise SystemExit("unpaired cases (see report)")
