# TAC-02 snapshot retirement proof

The read-only CLI `tools/audit/source_snapshot_retirement.py` inventories a pinned ancestral commit and complete workspace tree object, compares each relative tracked path including mode and Git blob ID, and lists every divergent blob. The `check` command requires the manifest committed on the candidate HEAD, unchanged inventory relative to the actual PR base, full root removal, no other tree changes except explicit new files, and no literal references to retired roots in surviving tracked text (except the new manifest and explicit new verification files). Git ancestry preserves recoverability; restore in a separate detached worktree at `origin_commit`. Nonblob entries in the retired trees are rejected. A PASS is structural evidence only, not numerical or engineering acceptance; require the affected real solver regression and independent review before merge. Literal search cannot prove absence of computed paths, external links, or binary references. Retire only reviewed workspaces, never rewrite history. Tests use real temporary Git repos, including tampered/discontinuous snapshots and surviving reference rejection. Producer ChatGPT/OpenAI, maintainer cxs503; 8 local controls passed; CI and independent review pending. No new dependencies or scientific gate changes.

## Explicit nested workspace layouts (v2)

For a workspace such as `cj12903/repo/`, use a declared wrapper rather than guessing a canonical path:

```bash
python tools/audit/source_snapshot_retirement.py --repo target --json manifest.json manifest \\
  --origin FULL_ORIGIN_SHA --root cj12903 --canonical-subdir cj12903=repo
```

The v2 manifest records the wrapper alongside the entire original root tree and every divergent relative Git object. Omitting the wrapper keeps the exact v1 format and behavior. A wrapper must cover **every** tracked entry in that root; an unmatched side file, invalid path, or mapping into any retired root is rejected. The checker recomputes the mapping at the origin and actual base, then enforces the original full-root deletion, non-retirement changes and literal-reference rules. No new exemptions for existing text references or archive inventories are introduced. A deliberate archived-provenance reference discovered by the gate requires a separately reviewed disposition; do not treat this as a bypass. The historical tree remains immutable and recoverable. SPH #1335 is a read-only inventory, not a retirement manifest or scientific approval; no SPH files are deleted by this change. The original eight controls and eight new real-Git controls passed locally (sixteen total); independent CI remains required.
