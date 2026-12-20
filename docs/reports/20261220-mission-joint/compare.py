"""Compare this local integration replay with Actions artifact 17349300430."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def require(condition, label):
    if not condition:
        raise ValueError(label)


def verify(path):
    root = Path(__file__).resolve().parent
    archive_hash = sha256(path.read_bytes()).hexdigest()
    require(archive_hash == "8a75dd3aea4f29d6500fadc2002f7e45643ea5546e99d323beb4e57ded2df58a", "archive")
    prefix = "benchmarks/DEM-ICE-FLOE-ARCHIMEDES-DRAFT/"
    result = prefix+"artifacts/results.json"
    with ZipFile(path) as z:
        require(len(z.namelist()) == 6 and z.testzip() is None, "ZIP")
        def pair(p):
            return [json.loads(b) for b in ((root/p).read_bytes(), z.read(p))]
        local, hosted = pair("dispatch.json")
        require(local["result"].pop("pending_delta_status") == 404, "premature delta")
        for proof, raw in zip([local, hosted], [(root/result).read_bytes(), z.read(result)], strict=True):
            require(proof["result"].pop("attempt_id"), "attempt")
            require(proof["result"]["approval_status"] == "pending", "approval")
            require(proof["result"]["solver"].pop("sha256") == sha256(raw).hexdigest(), "raw results")
            require(proof["result"]["solver"]["steps"] == 10000, "steps")
        require(local == hosted, "dispatch comparison")
        a, b = pair("resident.json")
        require(a.pop("source") == "bdbd81d0fd071d6c7901b5b5f40b6c21d669482e", "head")
        require(b.pop("source") == "d7e5b06b9e8ba36a364c614362ae921e847df0ba", "test merge")
        require(a == b and a["approvals"] == "pending", "routing")
        a, b = pair(result)
        changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        require(changed == ["generated", "runtime_s"], "result fields")
        figures = ["artifacts/fig_convergence.png", "artifacts/fig_settling.png"]
        for p in ["verdict.json", *figures]:
            require(z.read(prefix+p) == (root/(prefix+p)).read_bytes(), p)
    return dict(artifact_id=17349300430, artifact_sha256=archive_hash, solver_steps=10000,
                result_differences=changed, verdict_and_both_png_identical=True,
                observed=local["result"]["observed"], pending_capability_http_local=404,
                awaiting_acceptance=True, engineering_release=False)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
