# PACE project evidence

This file records durable decisions and qualification, not a claim that every agent or product works. References use stable project P/G IDs.

## Initial public baseline

- G-01 / P-01, P-04 — **adopt** within the tested POSIX scope. Public root `576e33aa25e428ef5a548287e1bc8dcfc39ebc4c` contains the generic initializer and checker. Local `python3 -B test-init-project.py` passed seven cases; a synthetic fresh project passed the documented initializer/checker path. Windows initializer is not implemented.
- G-02 / P-02, P-04 — **adopt** as a structural, offline check only. Same public root, local `python3 -B test-control-loop.py` passed 24 tests including replacement/graft/ancestry controls and matched evidence checks. Results are not a cryptographic identity check or release authority.
- G-03 / P-02, P-03 — **adopt** for hosted source qualification at the tested scope. Initially, the public source had reproducible local commands but no hosted execution. On 2026-12-30, [the first hosted source workflow](https://github.com/LiuChang0225/PACE/actions/runs/52711385866) passed on exact commit `509901fa89502d6243d1b48212cdb6d8d3419845`: seven initializer tests, 24 control/assessment tests, and the project fact structural checker. This qualifies the documented offline source checks on a standard hosted runner, not real product acceptance or comparative method effectiveness.
- G-02 / P-02 — **inconclusive** for method-outcome uplift. Structural and synthetic behavioral tests are not a blinded comparative study of practical engineering outcomes.
- G-02 / G-03 / P-02, P-03 — **candidate, pending independent review**: changed object scope and digest are computed from complete exact Git tree entries; regular fact blobs are structurally checked, Git repository overrides are rejected, and old textual-diff receipts require fresh review, and every new candidate requires a complete draft-bound independent declaration rather than a manual fallback. Core and Coordination setup from the current main remain unchanged. This candidate does not establish hosted or product qualification; retain the earlier exact hosted source evidence above.

Local baseline reproduced with Python 3.13.2 and Git 2.54.0, using synthetic temporary fixtures, no model calls or private project data. These are reproducible test outcomes, not a measured productivity claim. Update this evidence when the relevant outcome changes.
