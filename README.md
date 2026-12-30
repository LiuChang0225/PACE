# PACE

**Principles · Alignment · Controls · Evidence**

PACE is a reusable framework for agent-native engineering and cooperation. It is an open-source development toolkit, not a product runtime, project task tracker, or release authority.

## Two independent layers

**PACE Core**

- [design-principles](skills/design-principles/SKILL.md) — durable engineering trade-offs.
- [project-goals](skills/project-goals/SKILL.md) — measurable user outcomes and acceptance.
- [empirical-research](skills/empirical-research/SKILL.md) — falsifiable questions and evidence-backed decisions.

**PACE Coordination** — [pace-coordination](skills/pace-coordination/SKILL.md) organizes substantive multi-agent work using the existing backlog, dependencies, owners, independent review and one integration authority. It adapts the Noodle and pstack methods without installing their runtime.

Both layers use the portable [Agent Skills specification](https://agentskills.io/specification). Install them together by default; invoke Coordination only for explicit coordination or existing team work. Core works independently, including on hosts without team delegation. Ordinary single-agent work uses only relevant Core skills and small edits stay direct.

Requires Python 3.8+ (assignment expressions) and Git 2.30+ (`rev-parse --end-of-options`). The tools use only the Python standard library. Use the existing project-local setup below; no additional installation is needed on hosts that discover `.agents/skills/`.

For user-level installation or a different supported host discovery directory, copy or link each complete skill directory only when the destination name is absent. If the name exists, inspect it and preserve the installed version rather than copying over it. Include Coordination unless Core-only was chosen.

## Use in a project

Maintain project-specific facts in `PRINCIPLES.md`, `GOALS.md`, and `EVIDENCE.md`, with stable P/G IDs, owner-approved goals and constraints, and verifiable evidence. Link these files from the project's existing agent instructions. Keep project facts in their respective repositories; do not publish confidential material.

The small read-only structural check runs locally without dependencies:

```sh
python3 check-project.py /path/to/project
```

It checks presence, distinct fact files, unique declared IDs and explicit references, not the truth of metrics or product readiness. Keep approved policy, security, licensing, access and actual release acceptance in the owning project.

### Initialize a new project

From the PACE checkout, select an existing project directory and pass proposed principles and goals; repeat flags as needed:

```sh
python3 init-project.py /path/to/existing/project \
  --principle "Preserve original documents" \
  --goal "Review reliable extracted content"
python3 check-project.py /path/to/existing/project
```

One command creates missing fact templates, a short absent agent entry, and the four project-local skills under `.agents/skills/`. No second setup step is needed in a host that discovers this directory. Use `--core-only` to install just the three Core skills. Proposed goals, baselines, guardrails and evidence are not verified by setup.

**Existing project:** install the same skill set without changing its facts or agent instructions:

```sh
python3 init-project.py /path/to/existing/project --skills-only
# Optional: add --core-only to exclude Coordination.
```

Setup is offline and idempotent. Same-version files and existing unrelated skills are preserved; a missing or different official file inside an existing same-name skill is a conflict, not an upgrade. Review and resolve it yourself before retrying. Existing AGENTS.md and project facts are never overwritten; add any missing links manually. Core-only does not remove already installed skills. No Git repository, external service, model call or team execution is created by setup. If some fact files already exist with different content, setup refuses and writes nothing; add any remaining files manually.

Pass a real directory path with no symlink components. Setup refuses to follow links. On macOS, `/tmp` and `/var` are symlinks, so pass the resolved path, for example `$(realpath /tmp/my-project)`.

Safe automatic setup currently supports POSIX/macOS. On Windows or hosts using a different supported discovery directory, copy the selected three or four complete skill folders from `skills/` into that directory only when the names are absent or contents match; preserve any existing user version. Create `PRINCIPLES.md`, `GOALS.md`, and `EVIDENCE.md` manually using the same ID and evidence format as this repository. Select the discovered skill by name or explicitly ask the agent to use it; installation itself does not run the workflow.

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

These are original independent skills inspired by Lauren (poteto)'s public [pstack](https://github.com/cursor/plugins/tree/main/pstack), particularly [correction](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/correct/SKILL.md), [direct verification](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/principle-prove-it-works/SKILL.md), [iterative improvement](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/poteto-mode/playbooks/hillclimb.md) and [evaluation](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/poteto-mode/playbooks/eval.md). The independent V1.1 implementation also reflects lessons from the public [Elemental Agent Skills](https://github.com/frankchu91/elemental-agent-skills) comparison. It is neither Lauren's unpublished files nor a copy of community templates/scripts.

Skill discovery and structural checks have been demonstrated; comparative outcome improvement is not yet established by blinded evaluations.
