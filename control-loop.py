#!/usr/bin/env python3
"""Read-only development candidate guard and paired assessment; never grants release authority."""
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


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    raw = Path(path).read_bytes()
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(Invalid("non-finite JSON")))
    require(isinstance(value, dict) and type(value.get("schema")) is int and value["schema"] == 1, "invalid record schema")
    return value, digest(raw)


# Isolate Git from user/system config and locale so recorded diff hashes stay
# stable. Repository-local config can still apply; diff invocations therefore
# also pass explicit format flags.
GIT_ENV = {
    **{k: v for k, v in os.environ.items() if k not in ("GIT_EXTERNAL_DIFF", "GIT_DIFF_OPTS")},
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_TERMINAL_PROMPT": "0",
    "LC_ALL": "C",
    "LANG": "C",
}
DIFF_FLAGS = (
    "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color",
    "--src-prefix=a/", "--dst-prefix=b/", "--diff-algorithm=myers",
)
FACT_FILES = (("principles", "PRINCIPLES.md"), ("goals", "GOALS.md"), ("evidence", "EVIDENCE.md"))


def git(repo, *args):
    # Only fixed commands and explicitly checked arguments; no shell, hooks,
    # record-supplied execution, external diff or textconv.
    result = subprocess.run(["git", "--no-replace-objects", "--no-optional-locks", "-C", str(repo), *args],
                            capture_output=True, env=GIT_ENV)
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


def verify_artifact(root, row):
    member = relative_path(row.get("artifact"))
    require(hex_id(row.get("sha256"), 64), "invalid artifact hash")
    path = root / member
    require(path.resolve(strict=True) == path and path.is_file(), "artifact not a direct file in evidence root")
    h = hashlib.sha256()
    identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    before = path.stat()
    with path.open("rb") as f:
        opened = os.fstat(f.fileno())
        require(stat.S_ISREG(opened.st_mode) and identity(opened) == identity(before), "artifact identity changed")
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        require(identity(os.fstat(f.fileno())) == identity(before) and identity(path.stat()) == identity(before)
                and path.resolve(strict=True) == path, "artifact identity changed")
    require(h.hexdigest() == row["sha256"], "artifact hash mismatch: " + member)


def load_facts(repo, rev, label):
    # Read exact Git objects, not dirty worktree bytes.
    checker = runpy.run_path(str(Path(__file__).with_name("check-project.py")))
    temp = tempfile.TemporaryDirectory(prefix="pace-control-facts-")
    paths = {}
    try:
        for kind, name in FACT_FILES:
            try:
                data = git(repo, "show", rev + ":" + name)
            except Invalid:
                raise Invalid(label + " project fact missing: " + name)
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


def guard(repo, record, evidence_root, target_ref):
    require(re.fullmatch(r"(?:https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/[1-9][0-9]*|local:[A-Za-z0-9_.-]+)",
                         record.get("task", "")), "explicit issue or local task reference required")
    require(all(text(record.get(k)) for k in ("author", "outcome", "baseline", "target")), "missing task outcome/owner/baseline/target")
    unique_text(record.get("guardrails"), "missing guardrails")
    allowed = [relative_path(v, allow_dir=True) for v in unique_text(record.get("paths"), "empty scope")]
    required = set(unique_text(record.get("requiredChecks"), "missing required checks"))
    candidate = record["candidate"]
    base, commit, tree = (candidate.get(k) for k in ("base", "commit", "tree"))
    require(all(hex_id(v, 40) for v in (base, commit, tree)), "exact candidate SHA/tree required")
    require(base != commit, "candidate equals base")
    require(isinstance(target_ref, str) and target_ref.startswith(("refs/heads/", "refs/remotes/")),
            "explicit caller-selected target ref required")
    git(repo, "check-ref-format", target_ref)
    require(git(repo, "rev-parse", "--verify", "--end-of-options", target_ref + "^{commit}").decode().strip() == base,
            "target ref no longer equals reviewed base")
    for ref in (base, commit):
        require(git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip() == ref,
                "candidate/base is not exact commit")
    require(git(repo, "rev-parse", commit + "^{tree}").decode().strip() == tree, "candidate tree mismatch")
    raw_ancestor(repo, base, commit)
    actual_diff = digest(git(repo, "diff", "--binary", *DIFF_FLAGS, base, commit))
    require(candidate.get("diffSha256") == actual_diff, "candidate diff hash mismatch")
    changes = [v.decode("utf-8", "strict") for v in git(repo, "diff", "--name-only", "-z", *DIFF_FLAGS, base, commit).split(b"\0") if v]
    require(changes and all(any(p == name or p.endswith("/") and name.startswith(p) for p in allowed) for name in changes),
            "changed paths outside declared scope")
    declared = canonical_ids(repo, base)
    for kind in ("principles", "goals"):
        require(set(unique_text(record.get(kind), "missing " + kind)) <= declared[kind], "unknown " + kind + " in reviewed base")
    validate_candidate_facts(repo, commit, changes)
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
    verify_artifact(root, review)
    plan = {k: v for k, v in record.items() if k not in ("candidate", "checks", "review")}
    plan_hash = digest(json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())
    require(review.get("planSha256") == plan_hash, "review plan hash mismatch")
    # Compare again after evidence checks, not just an early snapshot.
    require(git(repo, "rev-parse", "--verify", "--end-of-options", target_ref + "^{commit}").decode().strip() == base,
            "target ref changed during check")
    return {"state": "ready-for-integration-review", "candidate": commit, "tree": tree,
            "diffSha256": actual_diff, "planSha256": plan_hash, "targetBase": base, "paths": changes,
            "limits": review["limits"], "errors": [],
            "authority": "structural receipt only; no merge, approval, semantic correctness or release authority"}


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
    a = sub.add_parser("assess")
    for name in ("plan", "scores", "reveal", "evidence_root"):
        a.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "guard":
            record, _ = read_json(args.record)
            result = guard(args.repository, record, args.evidence_root, args.target_ref)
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
