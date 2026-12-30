# PACE project evidence

This file records durable decisions and qualification, not a claim that every agent or product works. References use stable project P/G IDs.

## Initial public baseline

- G-01 / P-01, P-04 — **adopt** within the tested POSIX scope. Public root `576e33aa25e428ef5a548287e1bc8dcfc39ebc4c` contains the generic initializer and checker. Local `python3 -B test-init-project.py` passed seven cases; a synthetic fresh project passed the documented initializer/checker path. Windows initializer is not implemented.
- G-02 / P-02, P-04 — **adopt** as a structural, offline check only. Same public root, local `python3 -B test-control-loop.py` passed 24 tests including replacement/graft/ancestry controls and matched evidence checks. Results are not a cryptographic identity check or release authority.
- G-03 / P-02, P-03 — **inconclusive** for hosted source qualification. The initial source has reproducible local commands, but hosted CI has not run. The next candidate will add a standard hosted source-only check and require actual run evidence before closing this gap.
- G-02 / P-02 — **inconclusive** for method-outcome uplift. Structural and synthetic behavioral tests are not a blinded comparative study of practical engineering outcomes.

Local baseline reproduced with Python 3.13.2 and Git 2.54.0, using synthetic temporary fixtures, no model calls or private project data. These are reproducible test outcomes, not a measured productivity claim. Update this evidence when the relevant outcome changes.
