# TAC-03 / TAC-08 cross-repository source inventory

This domain-neutral read-only utility reuses source_tree_gate.py metadata and eligibility checks. It compares byte identity between explicitly selected source roots of different repositories. Same basenames are only candidates for semantic review, never authorization to merge algorithms, move code, or retire evidence.

Input schema tensor.cross-repo-source-input/v1 accepts two or more unique repositories; each record names explicit roots and either a real local Git revision or an explicit complete Git Trees API response (one full tree or one complete subtree per root). Example:

```json
{"schema":"tensor.cross-repo-source-input/v1","repositories":[
  {"name":"A","roots":["src"],"git":{"path":"../A","ref":"HEAD"}},
  {"name":"B","roots":["pkg"],"git":{"path":"../B","ref":"HEAD"}}
]}
```

```sh
python tests/test_cross_repo_source_inventory.py -v
python tools/audit/cross_repo_source_inventory.py --input input.json --json result.json
```

Offline records have revision and trees (array of prefix/file objects), as recorded in the 2027-01-01 evidence summary; prefix "" denotes a full tree, while a source root denotes its recursive subtree. The collector must check that the tree IDs came from the pinned commit; this tool does not infer or attest that association. Exit 0 = inventory only; 2 = withheld. Existing ratchet and scientific gates are unchanged.

Actual local CLI run on complete Git Trees responses from 10 public Tensor repositories: 7,187 eligible Python files; zero exact cross-repository groups; 321 same-basename groups. Source roots and tree IDs are in cross_repo_source_inventory_20270101.json. This is limited to the explicitly selected roots, excludes files at most 100 bytes, and detects neither semantic duplication nor scientific validity. Platform backend includes backend tests; this is a source-tree census, not a statement that every eligible file is production code. No code relocation. Review candidate interfaces based on actual semantics and historical tests before assigning ownership. Seven real Git tests passed. Producer ChatGPT/OpenAI; maintainer cxs503; independent review pending.
