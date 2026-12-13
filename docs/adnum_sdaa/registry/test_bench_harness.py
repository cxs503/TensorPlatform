#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for bench_harness.py (CPU-only; SDAA paths are guarded).

Run:  python3 -m pytest test_bench_harness.py -q
      (or: python3 test_bench_harness.py  -- plain-assert fallback)
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_harness as bh  # noqa: E402


class FakeTensor:
    """Minimal tensor stand-in: only .device matters to the harness."""

    def __init__(self, device: str):
        self.device = type("D", (), {"__str__": lambda s: device})()


def test_timing_stats_percentiles():
    samples = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    st = bh.TimingStats.from_samples(samples, warmup=3)
    assert st.n == 10
    assert st.median_ms == 5.5
    assert abs(st.mean_ms - 5.5) < 1e-12
    assert st.p10_ms == 1.9
    assert st.p50_ms == 5.5
    assert st.p90_ms == 9.1
    assert st.std_ms > 0.0


def test_timing_stats_rejects_short_runs():
    try:
        bh.TimingStats.from_samples([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], warmup=1)
        raise AssertionError("expected ValueError for <7 rounds")
    except ValueError:
        pass


def test_timed_cpu_runs_and_reports():
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        return 42

    st, out = bh.timed(fn, "cpu", warmup=2, rounds=7)
    assert out == 42
    assert calls["n"] == 9  # 2 warmup + 7 timed
    assert st.n == 7
    assert st.synchronize == "cpu(no-op)"
    assert all(s > 0 for s in st.samples_ms)


def test_timed_rejects_too_few_rounds():
    try:
        bh.timed(lambda: 1, "cpu", warmup=1, rounds=3)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_residency_pass_and_violation():
    good = FakeTensor("cpu")
    bh.assert_device_resident([good], "cpu")  # must not raise
    bad = FakeTensor("cpu")
    try:
        bh.assert_device_resident([bad], "sdaa:0", label="x")
        raise AssertionError("expected DeviceResidencyError")
    except bh.DeviceResidencyError:
        pass


def test_timed_checks_residency_every_round():
    # CPU-declared run with CPU outputs passes residency every round
    def fn2():
        return FakeTensor("cpu")

    st, _ = bh.timed(fn2, "cpu", warmup=1, rounds=7,
                     check_outputs=lambda: [FakeTensor("cpu")])
    assert st.n == 7


def test_compute_metrics_ratios():
    def mk(ms):
        return bh.TimingStats.from_samples([ms] * 7, warmup=1)

    m = bh.compute_metrics(t_a1_opt=mk(10.0), t_ad=mk(20.0),
                           t_f=mk(4.0), t_b=mk(6.0), t0=mk(5.0))
    assert abs(m["ad_time_ratio"] - 2.0) < 1e-12
    assert abs(m["ad_speedup"] - 0.5) < 1e-12
    assert abs(m["fwd_bwd_overhead_ratio"] - 2.0) < 1e-12


def test_compute_metrics_none_handling():
    m = bh.compute_metrics(t_a1_opt=None, t_ad=None)
    assert m["ad_time_ratio"] is None
    assert m["ad_speedup"] is None
    assert m["fwd_bwd_overhead_ratio"] is None
    # zero denominator must not divide
    def mk(ms):
        return bh.TimingStats.from_samples([ms] * 7, warmup=1)
    m2 = bh.compute_metrics(t_a1_opt=mk(0.0), t_ad=mk(5.0))
    assert m2["ad_time_ratio"] is None


def _valid_results():
    def mk(ms):
        return bh.TimingStats.from_samples([ms] * 7, warmup=1).to_dict()
    return bh.build_results(
        case_id="C12", repo="TensorLBM", issue="cxs503/TensorLBM#3396",
        sha="ec13847a5d5e4c50385d5e041fecd0deb18fb52c",
        scope="local_operator",
        device={"type": "cpu", "dtype": "float64"},
        methods=[
            {"method": "A0", "timing": mk(5.0)},
            {"method": "A1_opt", "timing": mk(10.0)},
            {"method": "A3", "timing": mk(20.0)},
            {"method": "A5", "applicable": False,
             "not_applicable_reason": "no SDAA-optimized AD variant built yet"},
        ],
        metrics=bh.compute_metrics(mk(10.0), mk(20.0)),
        numerical={"verdict": "PASS", "max_rel_err": 1e-16, "tolerance": 1e-9,
                   "reference": "analytic backend"},
        verdict="PASS",
        provenance={"generated_by": "test", "generated_at": "2026-12-13T00:00:00Z"},
    )


def test_build_and_validate_roundtrip():
    res = _valid_results()
    errs = bh.validate_results(res)
    assert errs == [], errs


def test_validate_rejects_bad_sha():
    res = _valid_results()
    res["sha"] = "abc"
    errs = bh.validate_results(res)
    assert any("sha" in e for e in errs), errs


def test_validate_rejects_missing_required():
    res = _valid_results()
    del res["metrics"]
    errs = bh.validate_results(res)
    assert any("metrics" in e for e in errs), errs


def test_validate_rejects_bad_method_enum():
    res = _valid_results()
    res["methods"][0]["method"] = "A9"
    errs = bh.validate_results(res)
    assert any("A9" in e for e in errs), errs


def test_build_rejects_bad_inputs():
    try:
        bh.build_results("C12", "R", "I", "nothex", "local_operator",
                         {"type": "cpu", "dtype": "float64"}, [], {},
                         {"verdict": "PASS"}, "PASS", {"generated_by": "t",
                                                       "generated_at": "x"})
        raise AssertionError("expected ValueError for bad sha")
    except ValueError:
        pass
    try:
        bh.build_results("C12", "R", "I",
                         "ec13847a5d5e4c50385d5e041fecd0deb18fb52c",
                         "quantum_solver", {"type": "cpu", "dtype": "float64"},
                         [], {}, {"verdict": "PASS"}, "PASS",
                         {"generated_by": "t", "generated_at": "x"})
        raise AssertionError("expected ValueError for bad scope")
    except ValueError:
        pass
    # non-applicable without reason
    try:
        bh.build_results("C12", "R", "I",
                         "ec13847a5d5e4c50385d5e041fecd0deb18fb52c",
                         "local_operator", {"type": "cpu", "dtype": "float64"},
                         [{"method": "A5", "applicable": False}], {},
                         {"verdict": "PASS"}, "PASS",
                         {"generated_by": "t", "generated_at": "x"})
        raise AssertionError("expected ValueError for missing reason")
    except ValueError:
        pass


def test_sha256sums_generation():
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "a.txt"), "w") as f:
            f.write("alpha\n")
        sub = os.path.join(td, "sub")
        os.makedirs(sub)
        with open(os.path.join(sub, "b.txt"), "w") as f:
            f.write("beta\n")
        out = bh.write_sha256sums(td)
        lines = open(out).read().strip().splitlines()
        assert len(lines) == 2
        import hashlib
        expect_a = hashlib.sha256(b"alpha\n").hexdigest()
        assert lines[0].split()[0] == expect_a
        assert lines[0].split()[1] == "a.txt"
        assert "sub/b.txt" in lines[1]
        # regeneration is idempotent and excludes itself
        out2 = bh.write_sha256sums(td)
        assert open(out2).read() == open(out).read()


def test_probe_op_run_and_error():
    rec = bh.probe_op("fake_ok", lambda: 1.0, "cpu", rounds=7, warmup=1)
    assert rec["status"] == "RUN"
    assert rec["timing"]["n"] == 7
    assert rec["silent_cpu_fallback"] is False

    def boom():
        raise RuntimeError("synthetic failure")

    rec2 = bh.probe_op("fake_boom", boom, "cpu", rounds=7, warmup=1)
    assert rec2["status"] == "ERROR"
    assert "synthetic failure" in rec2["error"]
    assert rec2["timing"] is None


def test_probe_op_flags_device_mismatch():
    # declared cpu but output on sdaa -> mismatch flagged, not raised
    rec = bh.probe_op("fake_fallback", lambda: FakeTensor("sdaa:0"), "cpu",
                      rounds=7, warmup=1)
    assert rec["status"] == "RUN"
    assert rec["device_mismatch"] is True
    assert rec["silent_cpu_fallback"] is False
    assert rec["out_device"] == "sdaa:0"
    assert rec["timing"]["n"] == 7


def test_peak_memory_cpu_returns_none_with_caliber():
    val, peak, caliber = bh.peak_memory_after(lambda: 7, "cpu")
    assert val == 7
    assert peak is None
    assert caliber  # non-empty caliber note


def test_env_baseline_cpu_safe():
    info = bh.env_baseline()
    assert "torch_version" in info
    assert "python" in info
    # on a machine without SDAA the flag must be False, not an exception
    assert info.get("sdaa_available") in (True, False)


def test_assert_sdaa_real_refuses_without_device():
    import torch
    if torch.sdaa.is_available():
        return  # real card present: gate must pass
    try:
        bh.assert_sdaa_real("sdaa:0")
        raise AssertionError("expected RuntimeError without SDAA")
    except RuntimeError:
        pass


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {e!r}")
    print(f"{failed} failed")
    sys.exit(1 if failed else 0)
