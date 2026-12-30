# PACE project evidence

This file records durable decisions and qualification, not a claim that every agent or product works. References use stable project P/G IDs.

## Initial public baseline

- G-01 / P-01, P-04 — **adopt** within the tested POSIX scope. Public root `576e33aa25e428ef5a548287e1bc8dcfc39ebc4c` contains the generic initializer and checker. Local `python3 -B test-init-project.py` passed seven cases; a synthetic fresh project passed the documented initializer/checker path. Windows initializer is not implemented.
- G-02 / P-02, P-04 — **adopt** as a structural, offline check only. Same public root, local `python3 -B test-control-loop.py` passed 24 tests including replacement/graft/ancestry controls and matched evidence checks. Results are not a cryptographic identity check or release authority.
- G-03 / P-02, P-03 — **adopt** for hosted source qualification at the tested scope. Initially, the public source had reproducible local commands but no hosted execution. On 2026-12-30, [the first hosted source workflow](https://github.com/LiuChang0225/PACE/actions/runs/52711385866) passed on exact commit `509901fa89502d6243d1b48212cdb6d8d3419845`: seven initializer tests, 24 control/assessment tests, and the project fact structural checker. This qualifies the documented offline source checks on a standard hosted runner, not real product acceptance or comparative method effectiveness.
- G-02 / P-02 — **inconclusive** for method-outcome uplift. Structural and synthetic behavioral tests are not a blinded comparative study of practical engineering outcomes.
- G-02 / G-03 / P-02, P-03 — **adopt** locally for the hardened checker, guard and receipt collector on this candidate: candidate fact-file edits are structurally validated, inline-code IDs are checked, and recorded diffs use a canonical Git 2.24-compatible command that ignores user config such as `diff.context=0`. Hosted re-qualification of this merged candidate remains pending the source workflow; the earlier hosted pass still covers only commit `509901fa89502d6243d1b48212cdb6d8d3419845`. Receipt generation from `286b9fdd2ead4ab32f36aeb969e6b4f4c34f92e5` and Core/Coordination skill setup from `fccf031b020b29f10c100237900e68ed31530e7a` are retained.

Local baseline reproduced with Python 3.13.2 and Git 2.54.0, using synthetic temporary fixtures, no model calls or private project data. These are reproducible test outcomes, not a measured productivity claim. Update this evidence when the relevant outcome changes.
