"""Repository-specific check coverage is mandatory in multi-repo execution."""
from types import SimpleNamespace

import pytest

from tools.merge_master.cli import _guard_job_coverage


def args(repos, global_checks=()):
    return SimpleNamespace(repos=repos, required_check=global_checks)


@pytest.mark.parametrize("jobs,missing", [
    ({}, "TensorLBM,TensorPlatform"),
    ({"TensorPlatform": ["backend suite"]}, "TensorLBM"),
    ({"TensorLBM": ["Numerical integrity"]}, "TensorPlatform"),
    ({"TensorPlatform": ["backend suite"], "TensorLBM": []}, "TensorLBM"),
])
def test_multi_repo_global_names_cannot_replace_repository_jobs(jobs, missing):
    with pytest.raises(SystemExit, match=missing):
        _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], ["common"]), jobs)


@pytest.mark.parametrize("global_checks", [[], ["common"]])
def test_multi_repo_explicit_jobs_allow_additive_global_names(global_checks):
    _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], global_checks), {
        "TensorPlatform": ["backend suite"], "TensorLBM": ["Numerical integrity"],
    })


def test_single_repo_explicit_global_names_remain_compatible():
    _guard_job_coverage(args(["TensorPlatform"], ["backend suite"]), {})


def test_single_repo_without_any_required_names_is_refused():
    with pytest.raises(SystemExit, match="TensorPlatform"):
        _guard_job_coverage(args(["TensorPlatform"]), {})


def test_blank_global_name_still_refused():
    with pytest.raises(SystemExit, match="nonempty"):
        _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], [" "]), {
            "TensorPlatform": ["backend suite"], "TensorLBM": ["Numerical integrity"],
        })
