# PACE

**Principles · Alignment · Controls · Evidence**

PACE is a reusable framework for agent-native engineering and cooperation. It is an open-source development toolkit, not a product runtime, project task tracker, or release authority.

![PACE architecture: Core judgment skills, optional Coordination, project facts kept in the owning repository, and optional offline controls.](docs/pace-architecture.svg)

## Quick Start (One-Command Setup)

POSIX/macOS and Python 3.8+. The target project directory must already exist. Replace the principle, goal, and paths with your own. On macOS, `/tmp` and `/var` are symlinks, so pass a resolved path such as `$(realpath /tmp/my-project)`.

**New project, Core + Coordination.** Clone PACE, then initialize facts, `AGENTS.md`, and the four project-local skills under `.agents/skills/`:

```sh
git clone https://github.com/LiuChang0225/PACE.git
python3 PACE/init-project.py /path/to/existing/project \
  --principle "Preserve original documents" \
  --goal "Review reliable extracted content"
python3 PACE/check-project.py /path/to/existing/project
```

**Core skills only:**

```sh
python3 PACE/init-project.py /path/to/existing/project \
  --principle "Preserve original documents" \
  --goal "Review reliable extracted content" \
  --core-only
python3 PACE/check-project.py /path/to/existing/project
```

**Existing project, skills only** (facts and `AGENTS.md` stay unchanged):

```sh
python3 PACE/init-project.py /path/to/existing/project --skills-only
python3 PACE/init-project.py /path/to/existing/project --skills-only --core-only
```

**One-prompt Agent setup.** Paste into Cursor, Claude Code, Codex, or another Agent Skills host:

```
Set up PACE in the selected existing project directory.

Clone https://github.com/LiuChang0225/PACE.git if a local PACE checkout is not already available. Read that checkout; do not change it.

Use POSIX/macOS setup. If the project path contains symlink components, including macOS /tmp or /var, pass the realpath.

If PRINCIPLES.md, GOALS.md, and EVIDENCE.md are not yet present, run:
python3 <PACE>/init-project.py <project> --principle "<owner-supplied principle>" --goal "<owner-supplied goal>"
Repeat --principle and --goal as needed. Add --core-only only when Core skills only were requested.

If the project already has its facts and agent instructions, run:
python3 <PACE>/init-project.py <project> --skills-only
Add --core-only only when Core skills only were requested.

Then run:
python3 <PACE>/check-project.py <project>

Setup is offline and idempotent. Do not overwrite existing files. If init-project.py reports a conflict, a missing official file, or a different existing skill, stop and report it. Do not merge, publish, or start team execution. Proposed facts remain unverified until the owner confirms them.
```

Setup never silently overwrites. Same-version files are preserved; a missing or different official skill file is a conflict, not an upgrade. Existing `AGENTS.md` and project facts are left unchanged. Windows and custom discovery directories use the manual copy steps in Installation below.

## Design

PACE separates portable method from project facts. Judgment skills and stateless offline tools live in this repository. Each owning project keeps its own `PRINCIPLES.md`, `GOALS.md`, and `EVIDENCE.md`, with stable `P-xx` / `G-xx` IDs, owner-approved goals and constraints, and verifiable evidence.

The product has two independent skill layers, plus optional offline controls.

**PACE Core** is the default foundation for single-agent and multi-agent work. Three small elemental skills stay lightweight so capable models are not locked into rigid checklists:

- [design-principles](skills/design-principles/SKILL.md) — durable engineering trade-offs.
- [project-goals](skills/project-goals/SKILL.md) — measurable user outcomes and acceptance.
- [empirical-research](skills/empirical-research/SKILL.md) — falsifiable questions and evidence-backed decisions.

**PACE Coordination** is an optional orchestration layer on top of Core for substantive multi-agent work. [pace-coordination](skills/pace-coordination/SKILL.md) and [worker.md](skills/pace-coordination/worker.md) use the existing issues or backlog and the host's own delegation. They do not add a second scheduler or runtime.

**Optional offline deterministic controls** — `check-project.py` and `control-loop.py` (`receipt`, `guard`, `assess`) — bind changes and evidence to exact Git objects. They use the Python standard library only, make no network or LLM calls, and never auto-merge. They are structural gates for an accountable owner, never a substitute for human judgment or release authority.

**Proportionality.** Routine small edits stay direct and need only focused checks.

Both skill layers use the portable [Agent Skills specification](https://agentskills.io/specification). Install Core and Coordination together by default. Invoke Coordination only when the work actually needs it. Core works independently, including on hosts without team delegation.

## When to use PACE Coordination

**Use Coordination when:**

- it is explicitly requested;
- the work genuinely spans multiple agents, owners, or dependent sub-tasks;
- a consequential change benefits from bounded worker briefs (`worker.md`), an independent reviewer on the exact candidate, and a single integration owner;
- the host supports authorized team delegation.

**Do not use Coordination when:**

- the change is a routine edit or small bug fix;
- the work is ordinary single-agent development;
- the host has no team delegation. Core works standalone, and authorized work proceeds directly.

Coordination proceeds within approved scope. Share the split when review is requested or a material scope decision would benefit from it. It adds no second scheduler, no Noodle runtime, and no automatic merge. After two repeated failures, re-evaluate the root assumption. After three consecutive failures, investigate before another attempt. Never retry an unchanged approach without new evidence.

## Requirements

Requires Python 3.8+ (assignment expressions) and Git 2.30+ (`rev-parse --end-of-options`). The tools use only the Python standard library. Hosts that discover `.agents/skills/` need no extra install step after the project-local setup below.

## Installation

Choose Core skills only, or Core plus Coordination. Default setup installs all four skills.

### Project-local automatic setup (POSIX/macOS)

From the PACE checkout, select an existing project directory. Repeat `--principle` and `--goal` as needed.

**New project, Core + Coordination:** one command creates missing fact templates, a short absent `AGENTS.md`, and the four project-local skills under `.agents/skills/`:

```sh
python3 init-project.py /path/to/existing/project \
  --principle "Preserve original documents" \
  --goal "Review reliable extracted content"
python3 check-project.py /path/to/existing/project
```

**New project, Core skills only:** add `--core-only` to install just `design-principles`, `project-goals`, and `empirical-research`:

```sh
python3 init-project.py /path/to/existing/project \
  --principle "Preserve original documents" \
  --goal "Review reliable extracted content" \
  --core-only
```

**Existing project, skills only:** install skills without changing facts or `AGENTS.md`:

```sh
python3 init-project.py /path/to/existing/project --skills-only
python3 init-project.py /path/to/existing/project --skills-only --core-only
```

Proposed goals, baselines, guardrails and evidence are not verified by setup. No second setup step is needed in a host that discovers `.agents/skills/`.

Setup is offline and idempotent. Same-version files and existing unrelated skills are preserved; a missing or different official file inside an existing same-name skill is a conflict, not an upgrade. Review and resolve it yourself before retrying. Existing `AGENTS.md` and project facts are never overwritten; add any missing links manually. Core-only does not remove already installed skills. No Git repository, external service, model call or team execution is created by setup. If some fact files already exist with different content, setup refuses and writes nothing; add any remaining files manually.

Pass a real directory path with no symlink components. Setup refuses to follow links. On macOS, `/tmp` and `/var` are symlinks, so pass the resolved path, for example `$(realpath /tmp/my-project)`.

### Manual, user-level, Windows, or custom discovery directory

Safe automatic setup currently supports POSIX/macOS. For user-level installation, Windows, or a different supported host discovery directory, copy or link each complete skill directory only when the destination name is absent or the contents are identical. If the name exists with different contents, inspect it and preserve the installed version rather than copying over it.

Copy or link:

- `skills/design-principles`
- `skills/project-goals`
- `skills/empirical-research`
- `skills/pace-coordination` unless Core-only was chosen

Create `PRINCIPLES.md`, `GOALS.md`, and `EVIDENCE.md` manually using the same ID and evidence format as this repository. Select the discovered skill by name or explicitly ask the agent to use it; installation itself does not run the workflow.

## Use in a project

Maintain project-specific facts in `PRINCIPLES.md`, `GOALS.md`, and `EVIDENCE.md`, with stable P/G IDs, owner-approved goals and constraints, and verifiable evidence. Link these files from the project's existing agent instructions. Keep project facts in their respective repositories; do not publish confidential material.

The small read-only structural check runs locally without dependencies:

```sh
python3 check-project.py /path/to/project
```

It checks presence, distinct fact files, unique declared IDs and explicit references, not the truth of metrics or product readiness. Keep approved policy, security, licensing, access and actual release acceptance in the owning project.

### Verify tool behavior

The local standard-library test suites use temporary synthetic inputs only:

```sh
python3 -B test-init-project.py
python3 -B test-control-loop.py
python3 -B test-check-project.py
```

## Local development control loop (optional, offline)

Keep the approved issue as the work-item authority (or an explicit local task for
isolated work). For a consequential candidate, use one small external receipt,
not a second issue database. The command reads the original Git objects, canonical
base facts and local evidence; it does **not** execute supplied commands, change
files/issues/branches, start CI, merge, publish, verify reviewer identity or grant
approval. It reports a structural gate for an accountable integration owner.

```sh
python3 control-loop.py guard /path/to/project /path/to/task.json /path/to/evidence \
  --target-ref refs/heads/approved-integration
python3 -B test-control-loop.py
```

Use the actual intended, already refreshed target ref. A stale local ref cannot
establish remote freshness.
The guard ignores Git replacement objects and rejects ambient repository selectors; it proves ancestry from raw local commit parent headers, not graft/shallow metadata. Missing ancestry or the bounded traversal limit blocks; no lazy fetch is performed.
The declared scope is exact project-relative paths or directory prefixes ending
in `/`. Required checks must be pass/exit 0 and tied to that candidate, with real
artifact paths/hashes, environment and scope. A blocked or unavailable check
remains blocked; never redefine it as a pass. Reviewer identity/GO is a declared
independent observation, not a cryptographic signature.

### Collect a receipt (recommended)

Supply only the task plan and real check declarations, as JSON in a file or on
stdin (`-`). For example, save the following as `plan.json` after replacing the
illustrative values with the actual task and evidence:

```json
{
  "schema": 1, "task": "local:example", "author": "author-id",
  "principles": ["P-01"], "goals": ["G-01"],
  "outcome": "user result", "baseline": "observed behavior", "target": "acceptance",
  "guardrails": ["keep data"], "paths": ["path/to/change"],
  "requiredChecks": ["native-test"],
  "checks": [{"id":"native-test","status":"pass","exit":0,
    "command":"actual command (record only)","environment":"actual platform",
    "scope":"what was tested","artifact":"test.log"}]
}
```

After running the checks and refreshing the intended target ref yourself:

```sh
python3 control-loop.py receipt /path/to/project plan.json /path/to/evidence \
  --target-ref refs/heads/approved-integration --candidate HEAD --output /path/to/draft.json
```

Use the commit/ref that was actually tested (HEAD, exact commit, or full branch
ref). This derives base, candidate, tree, diff hash and artifact hashes; it
prints the draft's `receiptSha256`. It does not run recorded commands, fetch,
infer a pass, or supply a reviewer. Record actual failures and leave missing
checks absent; such drafts cannot pass Guard.

An independent reviewer reads that exact draft and inspects its candidate and
evidence. The reviewer writes their own `review-declaration.json` inside the
evidence root, declaring the printed draft hash, their identity, actual verdict,
scope and limits:

```json
{
  "schema": 1, "draftSha256": "<printed draft receiptSha256>",
  "reviewer": "<actual independent reviewer>",
  "verdict": "go", "scope": "<qualified scope>", "limits": ["<actual limitation>"]
}
```

Use `no-go` instead when appropriate. The reviewer binds the exact draft rather
than reusing an old declaration. Then collect and check the reviewed receipt:

```sh
python3 control-loop.py receipt /path/to/project /path/to/draft.json /path/to/evidence \
  --target-ref refs/heads/approved-integration --review review-declaration.json \
  --output /path/to/reviewed.json
python3 control-loop.py guard /path/to/project /path/to/reviewed.json /path/to/evidence \
  --target-ref refs/heads/approved-integration
```

Keep the generated draft bytes unchanged. The helper hashes and binds the
declaration, rechecks draft identity and current local target, and refuses stale
reviews or changed evidence. Collected reviews carry `draftSha256`; Guard
re-reads the declaration and matches its verdict, reviewer, scope, limits and
complete draft identity (including candidate and checks) every time. Removing
that field cannot turn a collected declaration into a legacy review. All
new-format candidates require this exact draft-bound declaration; an older
manual review cannot authorize a recomputed candidate. A declared GO also
has to satisfy Guard; a no-go remains blocked. Output must be a new
file in a direct existing directory (no alias or overwrite). Neither collection
nor Guard authenticates reviewer identity, proves a remote is current, or grants
integration/release authority.

### Receipt schema for custom producers

Prefer the collector. A custom producer may construct the identical canonical
draft (the receipt without its `review` field); serialize it as UTF-8 JSON
with sorted keys, two-space indentation, unescaped Unicode and a trailing
newline, with non-finite numbers forbidden. The independent reviewer must
attest the SHA-256 of those exact draft bytes in the declaration described
above. Guard rechecks both the draft and the declaration; no manual or
legacy review fallback exists for a new-format candidate.

For custom producers, bind the exact base commit, candidate commit and candidate
tree from Git. The shared collector computes the versioned object delta; prefer
it to a separately constructed receipt.

`deltaFormat: "git-tree-delta-v1"` hashes the complete changed object roster,
not a presentation diff. Read both exact commit trees using
`git --no-replace-objects ls-tree -r -t -z --full-tree <commit>`. Parse each row
as `mode type 40-hex-object-id TAB path NUL`. Omit nonempty parent directory
entries (their hashes are implied by descendants); retain explicit empty trees.
Compare entries by their raw path
bytes, and for each changed path in byte-sorted order append
`path NUL old-header NUL new-header NUL` (an absent header is empty).
Prepend the ASCII format name and one NUL, then SHA-256 the result as
`objectDeltaSha256`. Scope uses these same changed paths, including gitlinks and
mode changes. Worktree attributes and diff settings cannot change that roster.
The Guard still verifies exact commits, tree and raw ancestry; it is not a code
review or semantic acceptance test.

Older receipts carrying `diffSha256` used text-diff semantics. Keep them with
their exact historical tool for inspecting past evidence; they cannot authorize
integration through the new Guard. Collect a new draft and obtain a fresh
independent review before integrating. Do not rename or substitute the old hash.

Small task receipt shape (schematic strings; replace with actual evidence):

```json
{
  "schema": 1, "task": "local:example", "author": "author-id",
  "principles": ["P-01"], "goals": ["G-01"],
  "outcome": "user result", "baseline": "observed current behavior",
  "target": "approved acceptance", "guardrails": ["keep data"],
  "paths": ["path/to/change"], "requiredChecks": ["native-test"],
  "candidate": {"base":"<40hex>","commit":"<40hex>","tree":"<40hex>","deltaFormat":"git-tree-delta-v1","objectDeltaSha256":"<64hex>"},
  "checks": [{"id":"native-test","candidate":"<40hex>","status":"pass","exit":0,
    "command":"actual command (record only)","environment":"actual platform",
    "scope":"what was tested","artifact":"test.log","sha256":"<64hex>"}],
  "review": {"reviewer":"different-reviewer-id","candidate":"<40hex>","verdict":"go",
    "scope":"qualified scope","limits":["not all platforms"],"planSha256":"<64hex>",
    "draftSha256":"<64hex>","artifact":"review.json","sha256":"<64hex>"}
}
```

Use an explicit canonical GitHub issue URL for actual ticketed work. The separate
`planSha256` is SHA-256 of UTF-8 canonical JSON of every top-level field
**except** `candidate`, `checks`, and `review`
(`json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`
in Python). It is not an independent review substitute. The complete
`draftSha256` binds the plan, exact candidate and all check evidence together.
Any change requires a fresh independent declaration. The guard checks IDs from the approved base's three root
fact files, not a modified working tree; fact entries must be regular Git blobs. If the candidate commit changes
`PRINCIPLES.md`, `GOALS.md`, or `EVIDENCE.md`, those candidate versions must
still pass the same structural checker. Projects with different fact locations
can use the existing `check-project.py` directly until a supported guard layout
is defined. Routine small fixes still need only focused checks.

### Matched skill assessment

For a real comparison keep the *plan* (schema 1, question, rubricArtifact and
rubricSha256, criteria `{id,direction:"min"|"max",role:"objective"|"guardrail"}`,
cases `{id,kind:"authentic"|"trivial",requestArtifact,requestSha256,outputs:[{id,artifact,sha256},...two]}`)
and actual request/rubric/output files in an approved local evidence root.
Use randomly assigned opaque output labels, matched requests, fixed criteria and
one no-skill control per case. The evaluator sees the plan and blind output
artifacts, **not** the reveal. Record their scores first
(`schema:1, planSha256, rubricSha256, blindDeclared:true, evaluator, scores:
[{id,sha256,criteria:{criterionId:number,...}}]`), freeze the exact score-file
SHA before reveal, and keep the mapping separately from the evaluator.
Reveal `{schema:1,planSha256,scoresSha256,mapping:{opaqueId:"method"|"control"}}`.

```sh
python3 control-loop.py assess plan.json scores.json reveal.json /path/to/evidence
```

It verifies the actual artifact hashes, matched cases and frozen plan/score
binding, then returns per-case signed score differences. Negative differences
on any declared criterion are rejected; positive objective change on an
authentic case without regression yields **observed-improvement** only.
Equal/no authentic objective improvements are inconclusive. The exit code
describes structural validity, not whether the method won. This conservative
descriptive rule does not establish randomization, causality, statistical uplift,
or truth of a submitted rubric/score. The owner still decides based on actual
evidence, meaningful noise, and approved guardrails. No model calls are made.

## License

PACE original content is available under the [MIT License](LICENSE). No external implementation is bundled.

## Origin

The three Core skills were sparked by Lauren Tan (`@poteto`)'s [December 28, 2026 post](https://x.com/poteto/status/2137630422595231887). She described using `/design-principles`, `/project-goals`, and `/empirical-research` in a new project, and wrote that in 2027 those three elemental skills would probably be enough for agents to work more autonomously. Asked the same day whether pstack was retiring, she [replied](https://x.com/poteto/status/2137646172231909722) that it will shrink more. Her three skill files were not published with that post.

PACE Core is an original independent implementation. It is also inspired by Lauren Tan's public [pstack](https://github.com/cursor/plugins/tree/main/pstack), particularly [correction](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/correct/SKILL.md), [direct verification](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/principle-prove-it-works/SKILL.md), [iterative improvement](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/poteto-mode/playbooks/hillclimb.md) and [evaluation](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/poteto-mode/playbooks/eval.md). The independent V1.1 implementation also reflects lessons from the public [Elemental Agent Skills](https://github.com/frankchu91/elemental-agent-skills) comparison.

PACE Coordination is adapted from Lauren Tan's [Noodle](https://github.com/poteto/noodle) skills ([schedule](https://github.com/poteto/noodle/blob/82d2921c52370f23f29086de81ccfb600939c037/.agents/skills/schedule/SKILL.md), [execute](https://github.com/poteto/noodle/blob/82d2921c52370f23f29086de81ccfb600939c037/.agents/skills/execute/SKILL.md), [quality](https://github.com/poteto/noodle/blob/82d2921c52370f23f29086de81ccfb600939c037/.agents/skills/quality/SKILL.md), [reflect](https://github.com/poteto/noodle/blob/82d2921c52370f23f29086de81ccfb600939c037/.agents/skills/reflect/SKILL.md), [meditate](https://github.com/poteto/noodle/blob/82d2921c52370f23f29086de81ccfb600939c037/.agents/skills/meditate/SKILL.md)) and pstack ([poteto-mode](https://github.com/cursor/plugins/blob/af458a9b16b38f5777f6961c27cd628910380dfa/pstack/skills/poteto-mode/SKILL.md) worker and [shipping](https://github.com/cursor/plugins/blob/af458a9b16b38f5777f6961c27cd628910380dfa/pstack/skills/poteto-mode/playbooks/shipping.md) playbooks). PACE does not require or bundle Noodle's runtime.

PACE is an original, independent MIT-licensed implementation. It is not Lauren Tan's unpublished files, not affiliated with or endorsed by Cursor, pstack, or Noodle, and not a copy of community templates or scripts.

Skill discovery and structural checks have been demonstrated; comparative outcome improvement is not yet established by blinded evaluations.
