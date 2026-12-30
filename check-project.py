#!/usr/bin/env python3
"""Read-only structural check for one project's canonical method facts."""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

ID = re.compile(r"(?<![A-Za-z0-9_-])([PG]-[0-9]+)(?![A-Za-z0-9_-])")
DECL = re.compile(r"^\s*(?:#{1,6}\s+|\|\s*)(?:\*\*|\x60)?([PG]-[0-9]+)(?![A-Za-z0-9_-])")


def content_text(text):
    # Ignore fenced code and inline code examples; identifiers in actual prose count.
    fence = None
    lines = []
    for raw in text.splitlines():
        mark = re.match(r"^\s*(`{3,}|~{3,})", raw)
        if mark:
            if fence is None:
                fence = mark[1]
            elif mark[1][0] == fence[0] and len(mark[1]) >= len(fence):
                fence = None
            continue
        if fence is None:
            # Keep principle/goal IDs that appear inside inline code, including
            # spans that also contain other words (`see P-99`). Drop the rest of
            # the code text so examples do not become accidental prose.
            lines.append(re.sub(r"`+([^`]+)`+", lambda m: " ".join(ID.findall(m[1])), raw))
    return "\n".join(lines)


def content(path):
    return content_text(path.read_text(encoding="utf-8"))


def check_texts(texts):
    """The same structural validation for actual files and proposed in-memory facts."""
    errors, declarations = [], {}
    documents = {kind: content_text(text) for kind, text in texts.items()}
    for kind, prefix in (("principles", "P-"), ("goals", "G-")):
        counts = Counter(
            match[1]
            for line in documents[kind].splitlines()
            if (match := DECL.match(line)) and match[1].startswith(prefix)
        )
        if not counts:
            errors.append(f"{kind}: no stable {prefix}number IDs in headings or first table cells")
        for ident, count in sorted(counts.items()):
            if count != 1:
                errors.append(f"{kind}: duplicate declaration {ident}")
        declarations[kind] = set(counts)
    known = declarations["principles"] | declarations["goals"]
    for kind, text in documents.items():
        for ident in sorted(set(ID.findall(text)) - known):
            errors.append(f"{kind}: unknown reference {ident}")
    evidence = set(ID.findall(documents["evidence"]))
    for kind, declared in declarations.items():
        if declared and not (declared & evidence):
            errors.append(f"evidence: no reference to any declared {kind} ID")
    return errors


def check(paths):
    errors, texts = [], {}
    for kind, path in paths.items():
        try:
            texts[kind] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{kind}: cannot read {path}: {exc}")
    return errors if errors else check_texts(texts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="project root")
    for kind, default in (("principles", "PRINCIPLES.md"), ("goals", "GOALS.md"), ("evidence", "EVIDENCE.md")):
        parser.add_argument(f"--{kind}", type=Path, default=Path(default), help="override fact path, absolute or relative to project root")
    args = parser.parse_args()
    paths = {kind: args.project / getattr(args, kind) for kind in ("principles", "goals", "evidence")}
    if len({p.resolve() for p in paths.values()}) != len(paths):
        print("FAIL: distinct fact documents required", file=sys.stderr)
        return 1
    identities = set()
    for path in paths.values():
        try:
            info = path.stat()
        except OSError:
            continue  # check() reports missing/unreadable facts with their names.
        identity = (info.st_dev, info.st_ino)
        if identity in identities:
            print("FAIL: distinct fact documents required (same physical file)", file=sys.stderr)
            return 1
        identities.add(identity)
    errors = check(paths)
    if errors:
        print("FAIL: structural facts check\n" + "\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: fact files, unique declared IDs and evidence references. Not proof of semantic correctness or product acceptance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
