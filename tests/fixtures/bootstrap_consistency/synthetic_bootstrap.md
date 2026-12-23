# SYNTHETIC COLD-START PACKAGE (fixture for bootstrap_consistency tests)

All names in this document are synthetic (Foobar/Quux family). This file is
the audit *target* of the experiments; it is never written to by the audit.

WORLD: 2026-12-20 08:00:00 dispatcher heartbeat ok (live state via campaign_plans/nodes tables)

## KNOWN_TRAPS (append-only)
- 2026-12-01 synthetic trap one: endpoint probe target (Foobar)
- 2026-12-02 synthetic trap two: absent file probe target (Quux)
- 2026-12-03 synthetic trap three: missing file probe target (Foobar)
- 2026-12-04 synthetic trap four: present file probe target (Quux)
- 2026-12-05 synthetic trap five: failing command probe target (Foobar)

## PLAYBOOK (append-only)
- 2026-12-06 synthetic playbook line (not a trap; must not be parsed as one)
