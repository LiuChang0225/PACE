"""Real Git and small local artifacts, no command execution from records."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("control-loop.py")
sha = lambda data: hashlib.sha256(data).hexdigest()
DELTA_FORMAT = "git-tree-delta-v1"

class ControlLoop(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pace-dev-control-test-")
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        for name, data in {
            "PRINCIPLES.md": "## P-01 Integrity\n",
            "GOALS.md": "## G-01 Fast safe update\n",
            "EVIDENCE.md": "P-01 G-01 initial\n",
            "change.txt": "keep-a\nkeep-b\nbefore\nkeep-c\nkeep-d\n",
        }.items():
            (self.repo / name).write_text(data)
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        base = self.git("rev-parse", "HEAD").decode().strip()
        self.git("branch", "fixture-base", base)
        (self.repo / "change.txt").write_text("keep-a\nkeep-b\nafter\nkeep-c\nkeep-d\n")
        self.git("commit", "-qam", "candidate")
        candidate = self.git("rev-parse", "HEAD").decode().strip()
        self.record = {
            "schema": 1, "task": "local:fixture", "author": "author",
            "principles": ["P-01"], "goals": ["G-01"],
            "outcome": "safe faster stage", "baseline": "fixture baseline",
            "target": "fixture acceptance", "guardrails": ["retain data"],
            "paths": ["change.txt"], "requiredChecks": ["scope-test"],
            "candidate": {"base": base, "commit": candidate,
                          "tree": self.git("rev-parse", "HEAD^{tree}").decode().strip(),
                          "deltaFormat": DELTA_FORMAT, "objectDeltaSha256": self.delta(base, candidate)},
            "checks": [{"id": "scope-test", "candidate": candidate, "status": "pass",
                        "exit": 0, "command": "fixture command (record only)",
                        "environment": "synthetic", "scope": "fixture only",
                        "artifact": "test.log", "sha256": sha(b"PASS\n")}],
            "review": {"reviewer": "reviewer", "candidate": candidate, "verdict": "go",
                       "scope": "fixture only", "limits": ["not a release"],
                       "artifact": "review.json", "sha256": sha(b"{}\n")},
        }
        (self.evidence / "test.log").write_bytes(b"PASS\n")
        self.bind_review_fixture()

    def tearDown(self):
        self.temp.cleanup()

    def git_env(self, extra=None):
        home = self.root / "git-home"
        home.mkdir(exist_ok=True)
        (home / ".config").mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items()
               if k not in ("GIT_EXTERNAL_DIFF", "GIT_DIFF_OPTS", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT")}
        env.update({
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        })
        if extra:
            env.update(extra)
        return env

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "commit.gpgsign=false", "-C", str(self.repo), *args],
            env=self.git_env(),
        )

    def delta(self, base, candidate):
        # Independent encoding oracle, using full unquoted tree entry records.
        def read(rev):
            data = self.git("--no-replace-objects", "ls-tree", "-r", "-t", "-z", "--full-tree", rev)
            pairs = [row.split(b"\t", 1) for row in data.split(b"\0") if row]
            return {path: head for head, path in pairs
                    if not any(other.startswith(path + b"/") for _, other in pairs)}
        a, b = read(base), read(candidate)
        payload = DELTA_FORMAT.encode() + b"\0"
        for path in sorted(set(a) | set(b)):
            if a.get(path) != b.get(path):
                payload += b"\0".join((path, a.get(path, b""), b.get(path, b""), b""))
        return sha(payload)

    def bind_review_fixture(self):
        # A synthetic independent declaration for positive structural fixtures;
        # mutation tests retain old declaration bytes when checking stale review.
        plan = {k: v for k, v in self.record.items() if k not in ("candidate", "checks", "review")}
        review = self.record["review"]
        review["planSha256"] = sha(json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
        draft = {k: v for k, v in self.record.items() if k != "review"}
        raw = (json.dumps(draft, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
        review["draftSha256"] = sha(raw)
        declared = {"schema": 1, "draftSha256": review["draftSha256"],
                    **{k: review[k] for k in ("reviewer", "verdict", "scope", "limits")}}
        artifact = json.dumps(declared).encode()
        (self.evidence / review["artifact"]).write_bytes(artifact)
        review["sha256"] = sha(artifact)

    def recommit(self, message="updated"):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.refresh_candidate()

    def refresh_candidate(self):
        base = self.record["candidate"]["base"]
        candidate = self.git("rev-parse", "HEAD").decode().strip()
        self.record["candidate"].update(
            commit=candidate,
            tree=self.git("rev-parse", "HEAD^{tree}").decode().strip(),
            objectDeltaSha256=self.delta(base, candidate),
        )
        self.record["checks"][0]["candidate"] = candidate
        self.record["review"]["candidate"] = candidate
        self.bind_review_fixture()
        return candidate

    def guard(self, expected=0, reason=None, env=None):
        record = self.root / "record.json"
        record.write_text(json.dumps(self.record))
        r = subprocess.run([sys.executable, "-B", str(CLI), "guard", str(self.repo),
                            str(record), str(self.evidence), "--target-ref", "refs/heads/fixture-base"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, expected, r.stdout + r.stderr)
        result = json.loads(r.stdout)
        if reason:
            self.assertIn(reason, " ".join(result["errors"]))
        return result

    def test_exact_candidate_is_structurally_ready(self):
        self.assertEqual(self.guard()["state"], "ready-for-integration-review")

    def test_replaced_candidate_cannot_authorize_replacement_tree(self):
        original = self.record["candidate"]["commit"]
        base = self.record["candidate"]["base"]
        (self.repo / "change.txt").write_text("replacement\n")
        self.git("commit", "-qam", "replacement")
        replacement_tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        replacement = self.git("commit-tree", replacement_tree, "-p", base, "-m", "replacement").decode().strip()
        self.git("replace", original, replacement)
        self.record["candidate"].update(
            tree=self.git("rev-parse", original + "^{tree}").decode().strip(),
            objectDeltaSha256=self.delta(base, original),
        )
        self.assertNotEqual(self.git("--no-replace-objects", "rev-parse", original + "^{tree}").decode().strip(),
                            self.record["candidate"]["tree"])
        self.guard(1, "tree")

    def test_grafted_parent_cannot_authorize_unrelated_candidate(self):
        base = self.record["candidate"]["base"]
        tree = self.record["candidate"]["tree"]
        orphan = self.git("commit-tree", tree, "-m", "unrelated").decode().strip()
        (self.repo / ".git/info/grafts").write_text(orphan + " " + base + "\n")
        self.record["candidate"].update(commit=orphan,
            objectDeltaSha256=self.delta(base, orphan))
        self.record["checks"][0]["candidate"] = orphan
        self.record["review"]["candidate"] = orphan
        self.guard(1, "ancestry")

    def test_shallow_metadata_cannot_hide_available_raw_parent(self):
        candidate = self.record["candidate"]["commit"]
        (self.repo / ".git/shallow").write_text(candidate + "\n")
        self.assertEqual(self.guard()["state"], "ready-for-integration-review")

    def test_stale_candidate_tree(self):
        self.record["candidate"]["tree"] = "0" * 40
        self.guard(1, "tree")

    def test_review_and_checks_stale_after_candidate_change(self):
        (self.repo / "change.txt").write_text("newer\n")
        self.git("commit", "-qam", "newer")
        new = self.git("rev-parse", "HEAD").decode().strip()
        self.record["candidate"].update(commit=new,
            tree=self.git("rev-parse", "HEAD^{tree}").decode().strip(),
            objectDeltaSha256=self.delta(self.record["candidate"]["base"], new))
        self.guard(1, "candidate")

    def test_target_ref_advanced(self):
        self.git("branch", "-f", "fixture-base", "HEAD")
        self.guard(1, "target")

    def test_unapproved_changed_path(self):
        self.record["paths"] = ["other.txt"]
        self.guard(1, "scope")

    def test_missing_required_check(self):
        self.record["checks"] = []
        self.guard(1, "required")

    def test_review_author_mismatch(self):
        self.record["review"]["reviewer"] = self.record["author"]
        self.guard(1, "independent")

    def test_changed_declared_target_invalidates_review(self):
        self.record["target"] = "changed after review"
        self.guard(1, "review declaration draft hash mismatch")

    def test_review_author_case_alias(self):
        self.record["review"]["reviewer"] = " AUTHOR "
        self.guard(1, "independent")

    def test_modified_artefact(self):
        (self.evidence / "test.log").write_text("modified")
        self.guard(1, "hash")

    def test_unrecognized_goal(self):
        self.record["goals"] = ["G-99"]
        self.guard(1, "goal")

    def test_outside_artifact(self):
        (self.root / "outside.log").write_text("PASS\n")
        self.record["checks"][0]["artifact"] = "../outside.log"
        self.guard(1, "artifact")

    def test_failed_check_cannot_be_ready(self):
        self.record["checks"][0].update(status="fail", exit=1)
        self.guard(1, "pass")

    def test_stale_worktree_not_authority(self):
        (self.repo / "GOALS.md").write_text("## G-99\n")
        self.assertEqual(self.guard()["state"], "ready-for-integration-review")

    def test_valid_candidate_fact_edit_is_structurally_ready(self):
        (self.repo / "GOALS.md").write_text("## G-01 Fast safe update\nKeep the measured path honest.\n")
        self.record["paths"] = ["change.txt", "GOALS.md"]
        self.recommit("valid goals edit")
        self.assertEqual(self.guard()["state"], "ready-for-integration-review")

    def test_candidate_fact_edit_deleting_goals_is_blocked(self):
        (self.repo / "GOALS.md").write_text("# Goals removed\n")
        self.record["paths"] = ["change.txt", "GOALS.md"]
        self.recommit("broken goals")
        self.guard(1, "candidate project fact structure invalid")

    def test_candidate_fact_edit_unknown_id_is_blocked(self):
        (self.repo / "EVIDENCE.md").write_text("P-01 G-01 initial\nSee P-99.\n")
        self.record["paths"] = ["change.txt", "EVIDENCE.md"]
        self.recommit("unknown evidence id")
        self.guard(1, "candidate project fact structure invalid")

    def hostile_git_env(self):
        hostile_home = self.root / "hostile-home"
        hostile_home.mkdir()
        (hostile_home / ".gitconfig").write_text(
            "[color]\n\tui = always\n\tdiff = always\n"
            "[diff]\n\tcontext = 0\n\tnoprefix = true\n\tmnemonicPrefix = true\n"
            "\trelative = true\n\talgorithm = histogram\n\trenames = true\n"
            "\texternal = /bin/false\n"
            "[core]\n\tquotePath = false\n"
            "[commit]\n\tgpgsign = true\n"
        )
        for key, value in (
            ("color.ui", "always"), ("diff.context", "0"), ("diff.noprefix", "true"),
            ("diff.mnemonicPrefix", "true"), ("diff.relative", "true"),
            ("diff.algorithm", "histogram"), ("diff.renames", "true"),
            ("core.quotePath", "false"),
        ):
            self.git("config", key, value)
        return {
            **os.environ,
            "HOME": str(hostile_home),
            "XDG_CONFIG_HOME": str(hostile_home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }

    def test_object_delta_hash_ignores_diff_config_and_attributes(self):
        env = self.hostile_git_env()
        for key, value in (("diff.ignoreSubmodules", "all"), ("core.abbrev", "4"),
                           ("diff.indentHeuristic", "false")):
            self.git("config", key, value)
        (self.repo / ".gitattributes").write_text("change.txt -diff\n")
        (self.repo / ".git/info/attributes").write_text("change.txt -diff\n")
        documented = self.delta(self.record["candidate"]["base"], self.record["candidate"]["commit"])
        self.assertEqual(documented, self.record["candidate"]["objectDeltaSha256"])
        self.assertEqual(self.guard(env=env)["state"], "ready-for-integration-review")
        draft = self.root.resolve() / "hostile-draft.json"
        status = self.collect(self.plan_declaration(), draft, "--candidate", "HEAD", stdin=True, env=env)
        self.assertEqual(status["state"], "draft-no-review")
        self.assertEqual(json.loads(draft.read_bytes())["candidate"]["objectDeltaSha256"], documented)

    def test_ignored_gitlink_cannot_hide_out_of_scope_change(self):
        base = self.record["candidate"]["base"]
        self.git("update-index", "--add", "--cacheinfo", f"160000,{base},excluded-link")
        self.git("commit", "-qm", "gitlink")
        self.refresh_candidate()
        expected = self.record["candidate"]["objectDeltaSha256"]
        self.git("config", "diff.ignoreSubmodules", "all")
        self.git("config", "core.abbrev", "4")
        self.assertEqual(expected, self.delta(base, self.record["candidate"]["commit"]))
        self.guard(1, "scope")
        self.record["paths"].append("excluded-link")
        self.bind_review_fixture()
        self.assertEqual(set(self.guard()["paths"]), {"change.txt", "excluded-link"})

    def test_nested_file_does_not_expand_parent_scope(self):
        (self.repo / "folder").mkdir()
        (self.repo / "folder/inside.txt").write_text("new")
        self.recommit()
        self.record["paths"].append("folder/inside.txt")
        self.bind_review_fixture()
        self.assertEqual(set(self.guard()["paths"]), {"change.txt", "folder/inside.txt"})

    def test_explicit_empty_tree_is_in_scope(self):
        def mktree(data):
            return subprocess.check_output(
                ["git", "-C", str(self.repo), "mktree"], input=data, env=self.git_env()).decode().strip()
        empty = mktree(b"")
        tree = mktree(self.git("ls-tree", "HEAD") + f"040000 tree {empty}\tempty-folder\n".encode())
        candidate = self.git("commit-tree", tree, "-p", "HEAD", "-m", "empty folder").decode().strip()
        self.git("update-ref", "HEAD", candidate)
        self.refresh_candidate()
        self.guard(1, "scope")
        self.record["paths"].append("empty-folder")
        self.bind_review_fixture()
        self.assertEqual(set(self.guard()["paths"]), {"change.txt", "empty-folder"})

    def test_ambient_repository_selector_rejected(self):
        env = self.git_env({"GIT_DIR": str(self.repo / ".git"), "GIT_WORK_TREE": str(self.repo)})
        self.guard(1, "ambient Git repository selector", env=env)
        draft = self.root.resolve() / "ambient-draft.json"
        self.collect(self.plan_declaration(), draft, "--candidate", "HEAD", stdin=True, env=env,
                     expected=1, reason="ambient Git repository selector")
        self.assertFalse(draft.exists())

    def test_regular_candidate_fact_required(self):
        (self.repo / "EVIDENCE.md").unlink()
        (self.repo / "EVIDENCE.md").symlink_to("P-01 G-01")
        self.recommit()
        self.record["paths"].append("EVIDENCE.md")
        self.bind_review_fixture()
        self.guard(1, "regular Git blob")

    def test_legacy_delta_receipt_requires_fresh_review(self):
        c = self.record["candidate"]
        c.pop("deltaFormat")
        c["diffSha256"] = c.pop("objectDeltaSha256")
        self.guard(1, "regenerate receipt and review")

    def collect(self, record, output, *args, expected=0, reason=None, stdin=False, env=None):
        cmd = [sys.executable, "-B", str(CLI), "receipt", str(self.repo),
               "-" if stdin else str(record), str(self.evidence), "--target-ref", "refs/heads/fixture-base",
               "--output", str(output), *args]
        r = subprocess.run(cmd, input=json.dumps(record) if stdin else None, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, expected, r.stdout + r.stderr)
        result = json.loads(r.stdout)
        if reason:
            self.assertIn(reason, " ".join(result["errors"]))
        return result

    def plan_declaration(self):
        plan = {k: v for k, v in self.record.items() if k not in ("candidate", "review")}
        plan["checks"] = [{k: v for k, v in row.items() if k not in ("candidate", "sha256")} for row in plan["checks"]]
        return plan

    def make_draft(self, plan=None):
        output = self.root.resolve() / "draft.json"
        status = self.collect(self.plan_declaration() if plan is None else plan, output,
                              "--candidate", "HEAD", stdin=True)
        self.assertEqual(status["state"], "draft-no-review")
        self.assertEqual(status["receiptSha256"], sha(output.read_bytes()))
        return output

    def reviewer_fixture(self, draft, reviewer="fixture-reviewer", verdict="go"):
        # Unit fixture declaration, not a real independent product review.
        path = self.evidence / "fixture-review.json"
        path.write_text(json.dumps({"schema": 1, "draftSha256": sha(draft.read_bytes()), "reviewer": reviewer,
                                    "verdict": verdict, "scope": "unit fixture", "limits": ["synthetic only"]}))
        return path.name

    def test_receipt_draft_and_explicit_review_same_guard(self):
        draft = self.make_draft()
        content = json.loads(draft.read_bytes())
        self.assertEqual(content["candidate"], self.record["candidate"])
        self.assertEqual(content["checks"], self.record["checks"])
        self.assertNotIn("review", content)
        self.record = content
        self.guard(1, "review")
        review = self.reviewer_fixture(draft)
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", review)
        self.record = json.loads(final.read_bytes())
        self.assertEqual(self.record["review"]["sha256"], sha((self.evidence / review).read_bytes()))
        self.assertEqual(self.guard()["state"], "ready-for-integration-review")

    def test_collected_no_go_cannot_be_flipped_in_reviewed_receipt(self):
        draft = self.make_draft()
        review = self.reviewer_fixture(draft, verdict="no-go")
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", review)
        self.record = json.loads(final.read_bytes())
        self.guard(1, "verdict")
        self.record["review"]["verdict"] = "go"
        self.guard(1, "review declaration metadata mismatch")

    def test_collected_review_cannot_rebind_changed_check_evidence(self):
        draft = self.make_draft()
        review = self.reviewer_fixture(draft)
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", review)
        self.record = json.loads(final.read_bytes())
        self.guard()
        changed = b"different evidence after review\n"
        (self.evidence / "test.log").write_bytes(changed)
        self.record["checks"][0].update(command="different command", scope="different scope", sha256=sha(changed))
        self.guard(1, "review declaration draft hash mismatch")

    def test_collected_review_marker_cannot_be_removed(self):
        draft = self.make_draft()
        review = self.reviewer_fixture(draft)
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", review)
        self.record = json.loads(final.read_bytes())
        del self.record["review"]["draftSha256"]
        self.guard(1, "collected review draft identity missing")

    def test_collected_review_requires_original_generated_draft_bytes(self):
        draft = self.make_draft()
        changed = self.root.resolve() / "reformatted-draft.json"
        changed.write_text(json.dumps(json.loads(draft.read_bytes())))
        final = self.root.resolve() / "reviewed.json"
        self.collect(changed, final, "--review", self.reviewer_fixture(changed),
                     expected=1, reason="exact draft hash")
        self.assertFalse(final.exists())

    def test_legacy_nonjson_review_is_rejected(self):
        artifact = b"legacy review log\n"
        (self.evidence / "review.json").write_bytes(artifact)
        self.record["review"]["sha256"] = sha(artifact)
        self.record["review"].pop("draftSha256")
        self.guard(1, "fresh bound review")

    def test_legacy_manual_review_cannot_replay_new_delta_for_unreviewed_gitlink(self):
        # A formerly accepted manual review is reused by only recomputing
        # candidate fields and check/review candidate markers. It had not
        # actually reviewed the newly included gitlink.
        base = self.record["candidate"]["base"]
        self.git("update-index", "--add", "--cacheinfo", f"160000,{base},excluded-link")
        self.git("commit", "-qm", "gitlink")
        self.record["paths"].append("excluded-link")
        self.refresh_candidate()
        artifact = b"reviewed change.txt only\n"
        (self.evidence / "review.json").write_bytes(artifact)
        self.record["review"]["sha256"] = sha(artifact)
        self.record["review"].pop("draftSha256")
        self.guard(1, "fresh bound review")

    def test_bound_review_cannot_replay_recomputed_candidate(self):
        original_review = self.record["review"].copy()
        original_artifact = (self.evidence / "review.json").read_bytes()
        self.record["paths"].append("excluded-link")
        base = self.record["candidate"]["base"]
        self.git("update-index", "--add", "--cacheinfo", f"160000,{base},excluded-link")
        self.git("commit", "-qm", "unreviewed gitlink")
        new = self.refresh_candidate()
        self.record["review"] = original_review
        self.record["review"]["candidate"] = new
        (self.evidence / "review.json").write_bytes(original_artifact)
        self.guard(1, "review declaration draft hash mismatch")

    def test_receipt_preserves_failed_or_missing_checks(self):
        plan = self.plan_declaration()
        plan["checks"][0].update(status="fail", exit=7)
        draft = self.make_draft(plan)
        content = json.loads(draft.read_bytes())
        self.assertEqual((content["checks"][0]["status"], content["checks"][0]["exit"]), ("fail", 7))
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", self.reviewer_fixture(draft), expected=1, reason="not pass")
        self.assertFalse(final.exists())
        self.collect(draft, final, "--review", self.reviewer_fixture(draft, verdict="no-go"))
        self.record = json.loads(final.read_bytes())
        self.assertEqual(self.record["review"]["verdict"], "no-go")
        self.guard(1, "not pass")
        missing = self.root.resolve() / "incomplete.json"
        plan["checks"] = []
        self.collect(plan, missing, "--candidate", "HEAD", stdin=True)
        self.record = json.loads(missing.read_bytes())
        self.guard(1, "missing required checks")

    def test_receipt_rejects_stale_draft_and_target(self):
        draft = self.make_draft()
        review = self.reviewer_fixture(draft)
        changed = self.root.resolve() / "changed.json"
        content = json.loads(draft.read_bytes())
        content["target"] = "new goal after review"
        changed.write_text(json.dumps(content))
        final = self.root.resolve() / "reviewed.json"
        self.collect(changed, final, "--review", review, expected=1, reason="exact draft hash")
        self.assertFalse(final.exists())
        self.git("branch", "-f", "fixture-base", "HEAD")
        self.collect(draft, final, "--review", review, expected=1, reason="target ref")
        self.assertFalse(final.exists())

    def test_receipt_refuses_stale_artifact_or_self_review(self):
        draft = self.make_draft()
        final = self.root.resolve() / "reviewed.json"
        self.collect(draft, final, "--review", self.reviewer_fixture(draft, reviewer=" AUTHOR "),
                     expected=1, reason="independent reviewer")
        (self.evidence / "test.log").write_text("changed evidence")
        self.collect(draft, final, "--review", self.reviewer_fixture(draft),
                     expected=1, reason="artifact hash mismatch")
        self.assertFalse(final.exists())

    def test_receipt_does_not_run_declared_command_or_overwrite(self):
        plan = self.plan_declaration()
        marker = self.root / "never-executed"
        plan["checks"][0]["command"] = f"touch {marker}"
        draft = self.make_draft(plan)
        self.assertFalse(marker.exists())
        original = draft.read_bytes()
        self.collect(plan, draft, "--candidate", "HEAD", stdin=True, expected=1)
        self.assertEqual(draft.read_bytes(), original)
        alias = self.root.resolve() / "alias.json"
        alias.symlink_to(draft)
        self.collect(plan, alias, "--candidate", "HEAD", stdin=True, expected=1)
        self.assertEqual(draft.read_bytes(), original)
        directory_alias = self.root.resolve() / "alias-dir"
        directory_alias.symlink_to(self.evidence.resolve(), target_is_directory=True)
        self.collect(plan, directory_alias / "unexpected.json", "--candidate", "HEAD", stdin=True,
                     expected=1, reason="direct existing directory")
        self.assertFalse((self.evidence / "unexpected.json").exists())

    def test_receipt_file_input_scope_and_explicit_checks(self):
        plan = self.plan_declaration()
        input_file = self.root / "plan.json"
        output = self.root.resolve() / "draft.json"
        plan["paths"] = ["unrelated.txt"]
        input_file.write_text(json.dumps(plan))
        self.collect(input_file, output, "--candidate", "HEAD", expected=1, reason="outside declared scope")
        plan["paths"] = ["change.txt"]
        plan["checks"][0]["artifact"] = "../outside.log"
        input_file.write_text(json.dumps(plan))
        self.collect(input_file, output, "--candidate", "HEAD", expected=1, reason="invalid scope/artifact path")
        self.assertFalse(output.exists())
        plan["checks"][0]["artifact"] = "test.log"
        input_file.write_text(json.dumps(plan))
        self.collect(input_file, output, "--candidate", "HEAD")
        self.assertTrue(output.is_file())

    def assessment(self, expected=0, reason=None):
        # Plan and reveal are separate; scores bind exact canonical bytes and
        # only contain opaque labels. No model runner or hidden auto-scoring.
        p = self.root / "plan.json"
        s = self.root / "scores.json"
        k = self.root / "reveal.json"
        p.write_text(json.dumps(self.plan))
        self.scores["planSha256"] = sha(p.read_bytes())
        s.write_text(json.dumps(self.scores))
        self.reveal["planSha256"] = sha(p.read_bytes())
        self.reveal["scoresSha256"] = sha(s.read_bytes())
        k.write_text(json.dumps(self.reveal))
        r = subprocess.run([sys.executable, "-B", str(CLI), "assess", str(p), str(s), str(k), str(self.evidence)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, expected, r.stdout+r.stderr)
        result = json.loads(r.stdout)
        if reason:
            self.assertIn(reason, " ".join(result["errors"]))
        return result

    def make_eval(self):
        for name, data in {"rubric.txt": b"fixed rubric","real.txt":b"real","typo.txt":b"typo","opaque1.txt":b"a","opaque2.txt":b"b","opaque3.txt":b"c","opaque4.txt":b"d"}.items():
            (self.evidence/name).write_bytes(data)
        self.plan = {"schema": 1, "question": "does method improve correctness?",
            "rubricArtifact": "rubric.txt", "rubricSha256": sha(b"fixed rubric"), "criteria": [
                {"id": "correct", "direction": "max", "role": "objective"},
                {"id": "effort", "direction": "min", "role": "guardrail"}],
            "cases": [{"id": "real", "kind": "authentic", "requestSha256": sha(b"real"), "requestArtifact": "real.txt",
                       "outputs": [{"id": "opaque1", "sha256": sha(b"a"), "artifact": "opaque1.txt"},
                                   {"id": "opaque2", "sha256": sha(b"b"), "artifact": "opaque2.txt"}]},
                      {"id": "trivial", "kind": "trivial", "requestSha256": sha(b"typo"), "requestArtifact": "typo.txt",
                       "outputs": [{"id": "opaque3", "sha256": sha(b"c"), "artifact": "opaque3.txt"},
                                   {"id": "opaque4", "sha256": sha(b"d"), "artifact": "opaque4.txt"}]}]}
        self.scores = {"schema": 1, "rubricSha256": self.plan["rubricSha256"],
            "blindDeclared": True, "evaluator": "evaluator",
            "scores": [{"id": f"opaque{i}", "sha256": self.plan["cases"][(i-1)//2]["outputs"][(i-1)%2]["sha256"],
                        "criteria": {"correct": 1, "effort": 1}} for i in range(1,5)]}
        self.reveal = {"schema": 1, "mapping": {"opaque1": "control", "opaque2": "method",
                                                "opaque3": "method", "opaque4": "control"}}

    def test_equal_scores_inconclusive(self):
        self.make_eval()
        self.assertEqual(self.assessment()["verdict"], "inconclusive")

    def test_only_matched_observed_improvement(self):
        self.make_eval()
        self.scores["scores"][0]["criteria"]["correct"] = 0
        self.assertEqual(self.assessment()["verdict"], "observed-improvement")

    def test_guardrail_regression_not_improvement(self):
        self.make_eval()
        self.scores["scores"][0]["criteria"]["correct"] = 0
        self.scores["scores"][2]["criteria"]["effort"] = 3
        self.assertEqual(self.assessment()["verdict"], "reject")

    def test_unmatched_output_is_invalid(self):
        self.make_eval()
        self.scores["scores"].pop()
        self.assessment(1, "matched")

    def test_missing_actual_control(self):
        self.make_eval()
        self.reveal["mapping"]["opaque1"] = "method"
        self.assessment(1, "control")

    def test_changed_blind_output_invalid(self):
        self.make_eval()
        (self.evidence/"opaque1.txt").write_text("modified")
        self.assessment(1, "hash")

    def test_rubric_mismatch(self):
        self.make_eval()
        self.scores["rubricSha256"] = "0"*64
        self.assessment(1, "rubric")


if __name__ == "__main__":
    unittest.main()
