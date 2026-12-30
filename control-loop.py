#!/usr/bin/env python3
"""Candidate guard, receipt collection and paired assessment; never grants release authority."""
import argparse
import hashlib
import json
import math
import os
import stat
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile


class Invalid(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hex_id(value, length):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def text(value):
    return isinstance(value, str) and bool(value.strip())


def array(value):
    require(isinstance(value, list), "expected array")
    return value


def unique_text(value, reason):
    rows = array(value)
    require(rows and all(text(v) for v in rows), reason)
    require(len(set(rows)) == len(rows), reason)
    return rows


def read_record(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(Invalid("non-finite JSON")))
    require(isinstance(value, dict) and type(value.get("schema")) is int and value["schema"] == 1, "invalid record schema")
    return value, digest(raw)


def read_json(path):
    return read_record(Path(path).read_bytes())


# Object identities, not presentation diffs, define reviewed scope and hash.
DELTA_FORMAT = "git-tree-delta-v1"
REPO_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_NAMESPACE")
FACT_FILES = (("principles", "PRINCIPLES.md"), ("goals", "GOALS.md"), ("evidence", "EVIDENCE.md"))
_GIT_HOME = tempfile.TemporaryDirectory(prefix="pace-git-home-")
Path(_GIT_HOME.name, ".config").mkdir()


def git_env():
    require(not any(k in os.environ for k in REPO_ENV),
            "ambient Git repository selector set; invoke with explicit project only")
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_EXTERNAL_DIFF", "GIT_DIFF_OPTS", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT")}
    env.update({
        "HOME": _GIT_HOME.name,
        "XDG_CONFIG_HOME": str(Path(_GIT_HOME.name) / ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
        "LANG": "C",
    })
    return env


def git(repo, *args):
    # Only fixed commands and explicitly checked arguments; no shell, hooks,
    # record-supplied execution, external diff or textconv.
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-optional-locks", "-C", str(repo), *args],
        capture_output=True, env=git_env())
    require(result.returncode == 0, "git observation failed: " + args[0])
    return result.stdout


def raw_ancestor(repo, base, commit):
    # Raw parent headers, not merge-base's replace/graft/shallow-altered graph.
    # A locally available parent chain proves ancestry even in a shallow clone;
    # missing branches never stand in for proof and must not trigger a fetch.
    pending, seen = [commit], set()
    while pending and len(seen) < 4096:
        oid = pending.pop()
        if oid == base:
            return
        if oid in seen:
            continue
        seen.add(oid)
        try:
            raw = git(repo, "cat-file", "commit", oid)
        except Invalid:
            continue
        headers = raw.split(b"\n\n", 1)[0].splitlines()
        parents = [line[7:].decode("ascii") for line in headers if line.startswith(b"parent ")]
        require(all(hex_id(parent, 40) for parent in parents), "invalid raw ancestry header")
        pending.extend(reversed(parents))
    require(False, "exact raw ancestry not established (missing, unrelated or traversal limit)")


def relative_path(value, allow_dir=False):
    require(text(value) and "\\" not in value and not value.startswith("/"), "invalid scope/artifact path")
    parts = value[:-1].split("/") if allow_dir and value.endswith("/") else value.split("/")
    require(all(p not in ("", ".", "..") for p in parts), "invalid scope/artifact path")
    return value


def artifact_hash(root, member, capture=False):
    member = relative_path(member)
    path = root / member
    require(path.resolve(strict=True) == path and path.is_file(), "artifact not a direct file in evidence root")
    h = hashlib.sha256()
    parts = [] if capture else None
    identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    before = path.stat()
    with path.open("rb") as f:
        opened = os.fstat(f.fileno())
        require(stat.S_ISREG(opened.st_mode) and identity(opened) == identity(before), "artifact identity changed")
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
            if parts is not None:
                parts.append(chunk)
        require(identity(os.fstat(f.fileno())) == identity(before) and identity(path.stat()) == identity(before)
                and path.resolve(strict=True) == path, "artifact identity changed")
    return (h.hexdigest(), b"".join(parts)) if parts is not None else h.hexdigest()


def verify_artifact(root, row, capture=False):
    member = relative_path(row.get("artifact"))
    require(hex_id(row.get("sha256"), 64), "invalid artifact hash")
    result = artifact_hash(root, member, capture)
    actual, raw = result if capture else (result, None)
    require(actual == row["sha256"], "artifact hash mismatch: " + member)
    return raw


def tree_entries(repo, rev, *paths):
    args = ("--", *paths) if paths else ()
    raw = git(repo, "ls-tree", "-r", "-t", "-z", "--full-tree", rev, *args)
    entries = {}
    for row in raw.split(b"\0"):
        if not row:
            continue
        header, path = row.split(b"\t", 1)
        require(re.fullmatch(rb"[0-7]{6} (?:blob|commit|tree) [0-9a-f]{40}", header)
                and path and path not in entries, "invalid tree entry")
        entries[path] = header
    # Nonempty directory hashes are implied by their descendants; including
    # them as separate changes would expand every nested file's scope.
    # Keep explicitly committed empty trees, which have no descendant row.
    parents = {path.rsplit(b"/", 1)[0] for path in entries if b"/" in path}
    return {path: header for path, header in entries.items() if path not in parents}


def object_delta(repo, base, commit):
    before, after = tree_entries(repo, base), tree_entries(repo, commit)
    h = hashlib.sha256()
    h.update(DELTA_FORMAT.encode("ascii") + b"\0")
    changes = []
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path, b""), after.get(path, b"")
        if old == new:
            continue
        h.update(path + b"\0" + old + b"\0" + new + b"\0")
        changes.append(path.decode("utf-8", "strict"))
    return h.hexdigest(), changes


def require_delta_format(candidate):
    require(candidate.get("deltaFormat") == DELTA_FORMAT and "diffSha256" not in candidate,
            "legacy or unknown candidate delta format; regenerate receipt and review (historic receipts use their pinned tool)")


def load_facts(repo, rev, label):
    # Read exact Git objects, not dirty worktree bytes.
    checker = runpy.run_path(str(Path(__file__).with_name("check-project.py")))
    temp = tempfile.TemporaryDirectory(prefix="pace-control-facts-")
    paths = {}
    try:
        entries = tree_entries(repo, rev, *(name for _, name in FACT_FILES))
        for kind, name in FACT_FILES:
            entry = entries.get(name.encode("utf-8"))
            require(entry is not None, label + " project fact missing: " + name)
            require(entry.startswith((b"100644 blob ", b"100755 blob ")),
                    label + " project fact must be a regular Git blob: " + name)
            data = git(repo, "cat-file", "blob", entry.split(b" ")[-1].decode("ascii"))
            path = Path(temp.name) / name
            path.write_bytes(data)
            paths[kind] = path
        require(not checker["check"](paths), label + " project fact structure invalid")
        return temp, paths, checker
    except Exception:
        temp.cleanup()
        raise


def canonical_ids(repo, base):
    # Use existing project's checker parser and the exact base commit, not
    # dirty worktree bytes or a candidate's altered policy.
    temp, paths, checker = load_facts(repo, base, "base")
    try:
        return {kind: {m[1] for line in checker["content"](paths[kind]).splitlines()
                       if (m := checker["DECL"].match(line)) and m[1].startswith(prefix)}
                for kind, prefix in (("principles", "P-"), ("goals", "G-"))}
    finally:
        temp.cleanup()


def validate_candidate_facts(repo, commit, changes):
    # Task IDs stay bound to the approved base. If the candidate edits fact
    # files, those candidate versions must still pass the same structural rules.
    if {name for _, name in FACT_FILES}.intersection(changes):
        temp, _, _ = load_facts(repo, commit, "candidate")
        temp.cleanup()


def plan_fields(record):
    require(re.fullmatch(r"(?:https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/[1-9][0-9]*|local:[A-Za-z0-9_.-]+)",
                         record.get("task", "")), "explicit issue or local task reference required")
    require(all(text(record.get(k)) for k in ("author", "outcome", "baseline", "target")), "missing task outcome/owner/baseline/target")
    unique_text(record.get("guardrails"), "missing guardrails")
    allowed = [relative_path(v, allow_dir=True) for v in unique_text(record.get("paths"), "empty scope")]
    required = set(unique_text(record.get("requiredChecks"), "missing required checks"))
    return allowed, required


def target_base(repo, target_ref):
    require(isinstance(target_ref, str) and target_ref.startswith(("refs/heads/", "refs/remotes/")),
            "explicit caller-selected target ref required")
    git(repo, "check-ref-format", target_ref)
    return git(repo, "rev-parse", "--verify", "--end-of-options", target_ref + "^{commit}").decode().strip()


def observe_candidate(repo, base, commit, target_ref):
    require(all(hex_id(v, 40) for v in (base, commit)), "exact candidate SHA required")
    require(base != commit, "candidate equals base")
    require(target_base(repo, target_ref) == base, "target ref no longer equals reviewed base")
    for ref in (base, commit):
        require(git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip() == ref,
                "candidate/base is not exact commit")
    tree = git(repo, "rev-parse", commit + "^{tree}").decode().strip()
    require(hex_id(tree, 40), "exact candidate tree required")
    raw_ancestor(repo, base, commit)
    delta, changes = object_delta(repo, base, commit)
    return {"base": base, "commit": commit, "tree": tree, "deltaFormat": DELTA_FORMAT,
            "objectDeltaSha256": delta}, changes


def verify_plan_scope(repo, record, base, commit, changes, allowed):
    require(changes and all(any(p == name or p.endswith("/") and name.startswith(p) for p in allowed) for name in changes),
            "changed paths outside declared scope")
    declared = canonical_ids(repo, base)
    for kind in ("principles", "goals"):
        require(set(unique_text(record.get(kind), "missing " + kind)) <= declared[kind], "unknown " + kind + " in reviewed base")
    validate_candidate_facts(repo, commit, changes)


def plan_digest(record):
    plan = {k: v for k, v in record.items() if k not in ("candidate", "checks", "review")}
    return digest(json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())


def receipt_bytes(record):
    return (json.dumps(record, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


_REVIEW_FIELDS = {"schema", "draftSha256", "reviewer", "verdict", "scope", "limits"}


def verify_review_declaration(root, record):
    review = record["review"]
    raw = verify_artifact(root, review, capture=True)
    try:
        parsed = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        parsed = None
    # Legacy review artifacts need not be JSON; a declaration carrying the
    # explicit collector identity may never silently downgrade to legacy.
    marked = "draftSha256" in review
    declared = isinstance(parsed, dict) and "draftSha256" in parsed
    if not marked and not declared:
        return
    require(marked, "collected review draft identity missing")
    declaration, _ = read_record(raw)
    require(set(declaration) == _REVIEW_FIELDS, "invalid collected review declaration")
    require(all(review.get(k) == declaration[k] for k in ("reviewer", "verdict", "scope", "limits")),
            "review declaration metadata mismatch")
    draft = {k: v for k, v in record.items() if k != "review"}
    require(hex_id(review["draftSha256"], 64)
            and review["draftSha256"] == declaration["draftSha256"] == digest(receipt_bytes(draft)),
            "review declaration draft hash mismatch")


def guard(repo, record, evidence_root, target_ref):
    allowed, required = plan_fields(record)
    candidate = record["candidate"]
    base, commit, tree = (candidate.get(k) for k in ("base", "commit", "tree"))
    require(all(hex_id(v, 40) for v in (base, commit, tree)), "exact candidate SHA/tree required")
    require_delta_format(candidate)
    observed, changes = observe_candidate(repo, base, commit, target_ref)
    require(observed["tree"] == tree, "candidate tree mismatch")
    require(candidate == observed, "candidate object delta mismatch")
    verify_plan_scope(repo, record, base, commit, changes, allowed)
    root = Path(evidence_root).resolve(strict=True)
    require(root.is_dir(), "invalid evidence root")
    seen = set()
    for check in array(record.get("checks")):
        name = check.get("id")
        require(text(name) and name not in seen and name in required, "unknown or duplicate required check")
        seen.add(name)
        require(check.get("candidate") == commit, "check candidate mismatch")
        require(check.get("status") == "pass" and type(check.get("exit")) is int and check["exit"] == 0, "required check not pass")
        require(all(text(check.get(k)) for k in ("command", "environment", "scope")), "check command/environment/scope missing")
        verify_artifact(root, check)
    require(seen == required, "missing required checks")
    review = record["review"]
    require(text(review.get("reviewer")) and review["reviewer"].strip().casefold() != record["author"].strip().casefold(), "independent reviewer declaration required")
    require(review.get("candidate") == commit and review.get("verdict") == "go", "review candidate or verdict mismatch")
    require(text(review.get("scope")), "review scope missing")
    unique_text(review.get("limits"), "review limits required")
    verify_review_declaration(root, record)
    plan_hash = plan_digest(record)
    require(review.get("planSha256") == plan_hash, "review plan hash mismatch")
    # Compare again after evidence checks, not just an early snapshot.
    require(target_base(repo, target_ref) == base, "target ref changed during check")
    return {"state": "ready-for-integration-review", "candidate": commit, "tree": tree,
            "deltaFormat": DELTA_FORMAT, "objectDeltaSha256": observed["objectDeltaSha256"], "planSha256": plan_hash, "targetBase": base, "paths": changes,
            "limits": review["limits"], "errors": [],
            "authority": "structural receipt only; no merge, approval, semantic correctness or release authority"}


_PLAN_FIELDS = {"schema", "task", "author", "principles", "goals", "outcome", "baseline",
                "target", "guardrails", "paths", "requiredChecks", "checks"}
_CHECK_FIELDS = {"id", "status", "exit", "command", "environment", "scope", "artifact"}


def receipt_checks(root, rows, required, commit, collect):
    result, seen = [], set()
    for row in array(rows):
        expected = _CHECK_FIELDS if collect else _CHECK_FIELDS | {"candidate", "sha256"}
        require(isinstance(row, dict) and set(row) == expected, "unexpected check fields")
        name = row["id"]
        require(text(name) and name in required and name not in seen, "unknown or duplicate required check")
        seen.add(name)
        require(all(text(row[k]) for k in ("status", "command", "environment", "scope"))
                and type(row["exit"]) is int, "check status/exit/command/environment/scope must be declared")
        require(row["status"] != "pass" or row["exit"] == 0, "declared pass has nonzero exit")
        if collect:
            result.append({**row, "candidate": commit, "sha256": artifact_hash(root, row["artifact"])})
        else:
            require(row["candidate"] == commit, "check candidate mismatch")
            verify_artifact(root, row)
            result.append(row)
    return result


def write_new_receipt(output, data):
    # Only a new explicit regular path. Resolve parent first; no existing file,
    # symlink or hardlink can be replaced. Pin directory on POSIX when supported.
    path = Path(output).absolute()
    parent = path.parent.resolve(strict=True)
    require(parent == path.parent and parent.is_dir() and path.name not in ("", ".", ".."),
            "receipt output requires a direct existing directory")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    if os.open in os.supports_dir_fd and hasattr(os, "O_DIRECTORY"):
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
        try:
            require(parent.resolve(strict=True) == parent and os.path.samestat(parent.stat(), os.fstat(fd)),
                    "receipt output directory changed")
            out = os.open(path.name, flags, 0o600, dir_fd=fd)
            with os.fdopen(out, "wb") as f:
                f.write(data)
        finally:
            os.close(fd)
    else:
        with os.fdopen(os.open(parent / path.name, flags, 0o600), "wb") as f:
            f.write(data)


def receipt(repo, record, input_hash, evidence_root, target_ref, candidate_ref, review_artifact, output):
    root = Path(evidence_root).resolve(strict=True)
    require(root.is_dir(), "invalid evidence root")
    allowed, required = plan_fields(record)
    if review_artifact is None:
        require(set(record) == _PLAN_FIELDS and text(candidate_ref),
                "provide a plan/check declaration without candidate or review and --candidate")
        require(candidate_ref == "HEAD" or hex_id(candidate_ref, 40)
                or candidate_ref.startswith(("refs/heads/", "refs/remotes/")),
                "candidate must be HEAD, exact commit, or full branch ref")
        if candidate_ref.startswith("refs/"):
            git(repo, "check-ref-format", candidate_ref)
        commit = git(repo, "rev-parse", "--verify", "--end-of-options", candidate_ref + "^{commit}").decode().strip()
        base = target_base(repo, target_ref)
        candidate, changes = observe_candidate(repo, base, commit, target_ref)
        verify_plan_scope(repo, record, base, commit, changes, allowed)
        result = {**record, "candidate": candidate,
                  "checks": receipt_checks(root, record["checks"], required, commit, True)}
        state = "draft-no-review"
    else:
        require(set(record) == _PLAN_FIELDS | {"candidate"} and candidate_ref is None,
                "provide the generated draft and --review, without --candidate")
        require(digest(receipt_bytes(record)) == input_hash, "exact draft hash requires unchanged generated draft")
        candidate = record["candidate"]
        base, commit = candidate.get("base"), candidate.get("commit")
        require_delta_format(candidate)
        observed, changes = observe_candidate(repo, base, commit, target_ref)
        require(candidate == observed, "draft candidate identity changed")
        verify_plan_scope(repo, record, base, commit, changes, allowed)
        receipt_checks(root, record["checks"], required, commit, False)
        # The independent reviewer attests the printed exact draft hash; a
        # previously used declaration cannot be rebound to changed input.
        member = relative_path(review_artifact)
        review_hash, raw = artifact_hash(root, member, capture=True)
        declaration, _ = read_record(raw)
        require(set(declaration) == _REVIEW_FIELDS
                and declaration["draftSha256"] == input_hash, "review must attest exact draft hash")
        require(text(declaration["reviewer"]) and declaration["reviewer"].strip().casefold() != record["author"].strip().casefold(),
                "independent reviewer declaration required")
        require(declaration["verdict"] in ("go", "no-go") and text(declaration["scope"]), "explicit review verdict/scope required")
        unique_text(declaration["limits"], "review limits required")
        review = {k: declaration[k] for k in ("reviewer", "verdict", "scope", "limits")}
        review.update(candidate=commit, planSha256=plan_digest(record), artifact=member, sha256=review_hash,
                      draftSha256=input_hash)
        result = {**record, "review": review}
        if review["verdict"] == "go":
            guard(repo, result, root, target_ref)
        state = "review-attached-run-guard"
    require(target_base(repo, target_ref) == base, "target ref changed during collection")
    if review_artifact is None:
        require(git(repo, "rev-parse", "--verify", "--end-of-options", candidate_ref + "^{commit}").decode().strip() == commit,
                "candidate ref changed during collection")
    data = receipt_bytes(result)
    write_new_receipt(output, data)
    return {"state": state, "receiptSha256": digest(data), "candidate": commit, "targetBase": base,
            "planSha256": plan_digest(result), "errors": [],
            "authority": "local ref and declared evidence only; no approval, network refresh or release authority"}



def assess(plan, plan_hash, scores, scores_hash, reveal, evidence_root):
    root = Path(evidence_root).resolve(strict=True)
    require(root.is_dir(), "invalid evidence root")
    require(set(plan) == {"schema", "question", "rubricArtifact", "rubricSha256", "criteria", "cases"}, "unexpected plan fields")
    require(hex_id(plan.get("rubricSha256"), 64) and scores.get("rubricSha256") == plan["rubricSha256"], "rubric mismatch")
    verify_artifact(root, {"artifact": plan.get("rubricArtifact"), "sha256": plan.get("rubricSha256")})
    require(scores.get("planSha256") == plan_hash and reveal.get("planSha256") == plan_hash
            and reveal.get("scoresSha256") == scores_hash, "plan/scores hash mismatch")
    require(scores.get("blindDeclared") is True and text(scores.get("evaluator")), "blind evaluator declaration required")
    require(set(scores) == {"schema", "rubricSha256", "planSha256", "blindDeclared", "evaluator", "scores"}, "scores must contain opaque labels only")
    require(text(plan.get("question")), "assessment question missing")
    criteria = {}
    for row in array(plan.get("criteria")):
        name = row.get("id")
        require(set(row) == {"id", "direction", "role"} and text(name) and name not in criteria and row.get("direction") in ("min", "max")
                and row.get("role") in ("objective", "guardrail"), "invalid criterion")
        criteria[name] = row
    require(any(v["role"] == "objective" for v in criteria.values()) and any(v["role"] == "guardrail" for v in criteria.values()),
            "objective and guardrail criteria required")
    cases, outputs, kinds = {}, {}, set()
    for case in array(plan.get("cases")):
        case_id = case.get("id")
        require(set(case) == {"id", "kind", "requestSha256", "requestArtifact", "outputs"} and text(case_id) and case_id not in cases and case.get("kind") in ("authentic", "trivial")
                and hex_id(case.get("requestSha256"), 64), "invalid case")
        verify_artifact(root, {"artifact": case.get("requestArtifact"), "sha256": case.get("requestSha256")})
        kinds.add(case["kind"])
        pair = array(case.get("outputs"))
        require(len(pair) == 2, "matched output pair required")
        labels = []
        for output in pair:
            label = output.get("id")
            require(set(output) == {"id", "sha256", "artifact"} and text(label) and label not in outputs and hex_id(output.get("sha256"), 64), "invalid opaque output")
            verify_artifact(root, output)
            outputs[label] = output["sha256"]
            labels.append(label)
        cases[case_id] = (case["kind"], labels)
    require(kinds == {"authentic", "trivial"}, "authentic and trivial controls required")
    values = {}
    for row in array(scores.get("scores")):
        label = row.get("id")
        require(set(row) == {"id", "sha256", "criteria"} and label in outputs and label not in values
                and row["sha256"] == outputs[label], "matched opaque output score required")
        metrics = row["criteria"]
        require(set(metrics) == set(criteria) and all(type(x) in (int, float) and math.isfinite(x) for x in metrics.values()),
                "matched finite criterion scores required")
        values[label] = metrics
    require(set(values) == set(outputs), "matched score for every output required")
    mapping = reveal["mapping"]
    require(set(mapping) == set(outputs), "matched reveal mapping required")
    improvements, regressions, per_case = [], [], {}
    for case_id, (kind, pair) in cases.items():
        require({mapping[label] for label in pair} == {"method", "control"}, "one method and one no-skill control per case required")
        method = next(label for label in pair if mapping[label] == "method")
        control = next(label for label in pair if mapping[label] == "control")
        delta = {key: (values[method][key] - values[control][key]) * (1 if row["direction"] == "max" else -1)
                 for key, row in criteria.items()}
        require(all(math.isfinite(v) for v in delta.values()), "non-finite score difference")
        per_case[case_id] = delta
        # Any matched regression (including trivial overhead) prevents a
        # positive verdict. Improvements count only on authentic tasks.
        regressions += [(case_id, key) for key, value in delta.items() if value < 0]
        improvements += [(case_id, key) for key, value in delta.items() if value > 0 and kind == "authentic" and criteria[key]["role"] == "objective"]
    verdict = "reject" if regressions else "observed-improvement" if improvements else "inconclusive"
    return {"verdict": verdict, "matchedCases": len(cases), "differences": per_case,
            "improvements": improvements, "regressions": regressions, "errors": [],
            "authority": "paired descriptive observations only; declared blindness is not verified identity, causal or statistical uplift"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    g = sub.add_parser("guard")
    for name in ("repository", "record", "evidence_root"):
        g.add_argument(name, type=Path)
    g.add_argument("--target-ref", required=True)
    r = sub.add_parser("receipt", help="collect draft or independently declared review; never overwrite")
    for name in ("repository", "record", "evidence_root"):
        r.add_argument(name, type=Path)
    r.add_argument("--target-ref", required=True)
    r.add_argument("--candidate")
    r.add_argument("--review", help="review declaration relative to evidence root")
    r.add_argument("--output", type=Path, required=True)
    a = sub.add_parser("assess")
    for name in ("plan", "scores", "reveal", "evidence_root"):
        a.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "guard":
            record, _ = read_json(args.record)
            result = guard(args.repository, record, args.evidence_root, args.target_ref)
        elif args.action == "receipt":
            record, record_hash = read_record(sys.stdin.buffer.read()) if str(args.record) == "-" else read_json(args.record)
            result = receipt(args.repository, record, record_hash, args.evidence_root, args.target_ref, args.candidate, args.review, args.output)
        else:
            plan, plan_hash = read_json(args.plan)
            scores, scores_hash = read_json(args.scores)
            reveal, _ = read_json(args.reveal)
            result = assess(plan, plan_hash, scores, scores_hash, reveal, args.evidence_root)
        status = 0
    except (Invalid, OSError, UnicodeError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        result = {"state": "blocked", "errors": [str(exc)]}
        status = 1
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
