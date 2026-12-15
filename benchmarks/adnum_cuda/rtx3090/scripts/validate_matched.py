"""Verify full paired runs from raw samples. No PyTorch installation required."""
import argparse
import json
import math
import statistics
from pathlib import Path

SIZES = {
    "C08": ["N=16(dof=48,steps=26)", "N=32(dof=96,steps=72)", "N=64(dof=192,steps=205)"],
    "C09": [f"N={n}(dof={3*n**3},steps=3)" for n in [4, 8, 12, 16]],
    "C11": [f"P{p}_N={n}(dof={(p+1)*n},steps={s})" for p, n, s in
            [(2,12,17),(2,24,34),(2,48,67),(3,12,24),(3,24,47),(3,48,94),(3,192,374)]],
    "C13": [f"N={n}(dof={9*n*n})" for n in [16, 32, 64, 128]],
}
PINS = json.loads(Path(__file__).with_name("path_pins.json").read_text())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(row, device):
    case = row["case"]
    require(case in SIZES and row["size"] in SIZES[case], "unregistered workload")
    require(row["device"] == device and row["dtype"] == "fp64", "device or precision")
    require(row["source"] == PINS[case]["source"], "revision")
    for path, sha in PINS[case]["modules"].items():
        require(row["loaded_sha256"].get(path) == sha, f"source hash: {path}")
    require(row["threads"] > 0 and row["hardware"] and row["torch"], "environment")
    require(all(math.isfinite(x) for x in row["physics"].values()), "physics diagnostics")
    require(not {"--cfl", "--final-time"}.intersection(x.split("=")[0] for x in row["argv"]),
            "custom integration parameters")
    n = row["reps"]
    require(type(n) is int and n >= 5 and row["status"] == "PASS", "repetitions or status")
    arms = {"A1-opt", "A1-opt-c", "A4", "A5"}
    if case == "C09":
        arms.add("Picard")
    if case == "C13":
        p = row["physics"]
        require(p["steps"] == 12 and p["fixed_topology"] is True, "trajectory")
        require(all(0 <= p[key] <= 1e-9 for key in ("field_error", "ibb_error")), "boundary parity")
        require(math.isfinite(p["mass_change"]), "mass diagnostic")
    require(set(row["methods"]) == arms, "missing comparator")
    require(len(row["order"]) == n + 2 and all(sorted(x) == sorted(arms) for x in row["order"]),
            "incomplete randomized blocks")
    medians = {}
    for key, arm in row["methods"].items():
        require("error" not in arm and arm["graphs"] >= 0, key)
        require((arm["graphs"] > 0) == (key in ("A1-opt-c", "A5")), "compilation evidence")
        t = arm["samples_ms"]
        require(len(t) == n and all(math.isfinite(v) and v > 0 for v in
                t + [arm["first_call_ms"], arm["warmup_ms"]]), "invalid samples")
        tol = 1.e-10 if key == "Picard" else 1.e-9
        require(len(arm["errors"]) == n + 2 and all(0 <= e <= tol for e in arm["errors"]),
                "reference mismatch")
        if device == "cuda":
            require(arm["peak_increment_bytes"] >= 0 and row["cuda"], "CUDA metadata")
        medians[key] = statistics.median(t)
        require(medians[key] == arm["median_ms"], "median")
    for mode, a, b in (("compiled", "A1-opt-c", "A5"), ("eager", "A1-opt", "A4")):
        require(math.isclose(row["analytic_over_ad"][mode], medians[a]/medians[b], rel_tol=1e-12),
                "speed ratio")
    return medians


def verify(root, device):
    summary = []
    environments = set()
    for case, sizes in SIZES.items():
        rows = [json.loads(line) for line in (root / (case + ".jsonl")).read_text().splitlines()]
        require(sorted(row["size"] for row in rows) == sorted(sizes), f"{case}: coverage")
        for row in rows:
            require(row["case"] == case, "wrong case")
            med = check(row, device)
            environments.add(tuple(row[k] for k in ("torch","python","cuda","hardware","threads","reps")))
            summary.append(dict(case=case, size=row["size"], medians_ms=med,
                                **row["analytic_over_ad"]))
    require(len(environments) == 1, "mixed environment")
    return summary


def paired_cards(a, b):
    for path in (a, b):
        verify(path, "cuda")
    meta = [json.loads((p/"C08.jsonl").read_text().splitlines()[0]) for p in (a, b)]
    for k in ("torch", "python", "cuda", "threads", "reps"):
        require(meta[0][k] == meta[1][k], f"mismatched {k}")
    names = [r["hardware"].lower() for r in meta]
    require(any("3090" in n for n in names) and any("a100" in n for n in names),
            "expected RTX 3090 and A100")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--device", choices=["cpu","cuda"], required=True)
    parser.add_argument("--second-card", type=Path)
    args = parser.parse_args()
    if args.second_card:
        require(args.device == "cuda", "two CUDA lanes required")
        paired_cards(args.root, args.second_card)
    print(json.dumps(verify(args.root, args.device), indent=2, allow_nan=False))
