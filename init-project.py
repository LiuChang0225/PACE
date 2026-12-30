#!/usr/bin/env python3
"""Initialize method fact documents in an explicitly selected project directory."""
import argparse
import os
from pathlib import Path
import stat
import runpy
import sys

FACTS = ("PRINCIPLES.md", "GOALS.md", "EVIDENCE.md")
ENTRY = "AGENTS.md"


def single_line(text):
    # splitlines recognizes Unicode NEL, LS and PS as well as ASCII line
    # separators. Check before strip so a boundary cannot disappear.
    if text.splitlines() != [text]:
        raise argparse.ArgumentTypeError("supply a nonempty single line, up to 2000 characters")
    text = text.strip()
    if not text or any(ord(c) < 32 for c in text) or len(text) > 2000:
        raise argparse.ArgumentTypeError("supply a nonempty single line, up to 2000 characters")
    return text


def open_project(path):
    """Open each directory component without following links (POSIX and macOS)."""
    path = Path(path).absolute()
    if ".." in path.parts:
        raise ValueError("project path must not contain '..'")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        try:
            info = os.lstat(current)
        except FileNotFoundError as exc:
            raise ValueError(f"project path does not exist: {current}") from exc
        if stat.S_ISLNK(info.st_mode):
            raise ValueError(
                "project path contains a symlink and will not be followed: "
                f"{current}. Pass the resolved real directory path "
                "(on macOS, /tmp and /var are symlinks; use realpath)"
            )
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"project path is not a directory: {current}")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def contents(principles, goals):
    pids = [f"P-{i:02d}" for i in range(1, len(principles) + 1)]
    gids = [f"G-{i:02d}" for i in range(1, len(goals) + 1)]
    principles_md = "# Project principles\n\nInitial owner-supplied proposals; confirm the durable rule before treating it as approved.\n"
    for ident, text in zip(pids, principles):
        principles_md += f"\n## {ident} · Proposed principle\n\n- Proposed rule: {text}\n"
    goals_md = "# Project goals\n\nInitial owner-supplied outcomes; acceptance remains unverified.\n"
    for ident, text in zip(gids, goals):
        goals_md += (f"\n## {ident} · Proposed outcome\n\n- Proposed outcome: {text}\n"
                     "\n- Baseline: not measured.\n- Target: awaiting confirmation.\n"
                     "- Guardrails: awaiting confirmation; existing safety and data boundaries stay in force.\n"
                     "- Measurement: not yet established.\n")
    evidence_md = ("# Project evidence\n\nNo project evidence has been collected by this initializer.\n\n"
                   f"- Applicable principles: {', '.join(pids)}.\n"
                   f"- Applicable goals: {', '.join(gids)}.\n"
                   "- Verdict: inconclusive.\n- Next action: confirm goals/principles and establish a real baseline.\n")
    entry_md = ("# Project development\n\nFor meaningful development, use the shared user-level Agent Skills "
                "`design-principles`, `project-goals`, and `empirical-research`. "
                "Read [PRINCIPLES.md](PRINCIPLES.md), [GOALS.md](GOALS.md), and [EVIDENCE.md](EVIDENCE.md). "
                "Update evidence when an outcome materially changes; keep routine edits lightweight. "
                "Existing permissions and safety boundaries remain in force.\n")
    return dict(zip((*FACTS, ENTRY), (text.encode("utf-8") for text in (principles_md, goals_md, evidence_md, entry_md))))


def existing(fd, name, expected):
    """Return absent, same, or existing; never follow links or read nonregulars."""
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return "absent"
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{name}: not a regular file; refusing")
    if name == ENTRY:
        # An existing AGENTS.md belongs to the project, not this initializer.
        return "existing"
    if info.st_size != len(expected):
        return "different"
    f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(f, "rb") as stream:
        actual = os.fstat(stream.fileno())
        if not stat.S_ISREG(actual.st_mode) or (actual.st_dev, actual.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError(f"{name}: changed during inspection; refusing")
        return "same" if stream.read(len(expected) + 1) == expected else "different"


def initialize(fd, desired):
    # Validate proposed bytes using the actual sibling CLI checker's same
    # parser and structural rules, before inspecting or writing project files.
    checker = runpy.run_path(str(Path(__file__).resolve().with_name("check-project.py")))
    errors = checker["check_texts"]({
        kind: desired[name].decode("utf-8")
        for kind, name in zip(("principles", "goals", "evidence"), FACTS)
    })
    if errors:
        raise ValueError("proposed project facts fail structural check; no files written: " + "; ".join(errors))
    states = {name: existing(fd, name, data) for name, data in desired.items()}
    conflicts = [name for name in FACTS if states[name] == "different"]
    if conflicts:
        raise ValueError("existing project facts differ; no files written: " + ", ".join(conflicts))
    pending = [name for name in FACTS if states[name] == "absent"]
    # A prior entry is preserved unchanged. Only introduce an entry when all
    # facts are new/identical to this initializer's own proposed templates.
    if states[ENTRY] == "absent":
        pending.append(ENTRY)
    for name in pending:
        f = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=fd)
        with os.fdopen(f, "wb") as stream:
            stream.write(desired[name])
        print(f"created {name}")
    for name in desired:
        if name not in pending:
            print(f"preserved {name}")
    if states[ENTRY] == "existing":
        print("Existing AGENTS.md was not changed. Add links to the three fact files yourself if missing.")
    print("Templates only: owner approval, baseline, evidence and acceptance remain unverified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="existing, explicitly selected project directory (no symlinks)")
    parser.add_argument("--principle", action="append", type=single_line, required=True, help="owner-supplied proposed rule; repeat as needed")
    parser.add_argument("--goal", action="append", type=single_line, required=True, help="owner-supplied proposed outcome; repeat as needed")
    args = parser.parse_args()
    if os.name != "posix":
        print("FAIL: safe directory-relative initializer currently requires POSIX/macOS; create PRINCIPLES.md, GOALS.md, and EVIDENCE.md manually using the format in README.md.", file=sys.stderr)
        return 1
    try:
        fd = open_project(args.project)
        try:
            initialize(fd, contents(args.principle, args.goal))
        finally:
            os.close(fd)
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}; existing files are never overwritten. Review partial state before retry.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
