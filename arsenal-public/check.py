"""Check that Kharak Arsenal ships no other author's name and no Prototech part.

    python check.py <Kharak-Arsenal folder>

Reads the files git tracks under Content/ and CoreParts/, the ones the Workshop upload carries. Fails when:
- a text file, or a file or folder name, holds a name from the repo's tests/banned-names.txt;
- a definition in Content/Data (comments left out) names anything Prototech: a block component, a grind result, a
  blueprint part. Kharak Arsenal is built from vanilla parts.
Binary files (models, textures, audio) are only checked by name. README.md beside this file says more.
Python 3.8+ and git, nothing else.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

BANNED = "tests/banned-names.txt"
SHIPPED = ("Content/", "CoreParts/")
TEXT_SUFFIXES = {".sbc", ".cs", ".xml", ".txt", ".sbl", ".resx", ".json", ".md"}
PROTOTECH_RX = re.compile(r"prototech", re.IGNORECASE)
COMMENT_RX = re.compile(r"<!--.*?-->", re.S)


def tracked(repo: Path) -> list:
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", *SHIPPED],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [f for f in out.split("\0") if f]


def parse_banned(text: str):
    """(name, regex) per line: a plain line matches anywhere, any case; "re:<pattern>" is a regex, any case."""
    rules, errors = [], []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            pattern = line[3:].strip() if line.startswith("re:") else re.escape(line)
            rules.append((line, re.compile(pattern, re.IGNORECASE)))
        except re.error as error:
            errors.append(f"{BANNED}:{number}: not a valid regex: {error}")
    return rules, errors


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="replace")


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def check(repo: Path) -> list:
    banned_path = repo / BANNED
    if not banned_path.exists():
        return [f"{BANNED} is missing: it lists the names Kharak Arsenal must not ship"]
    rules, errors = parse_banned(banned_path.read_text(encoding="utf-8-sig"))
    if not rules:
        errors.append(f"{BANNED} lists no names")
    files = tracked(repo)
    if not files:
        errors.append("git tracks nothing under Content/ or CoreParts/")
    for name in files:
        for label, rx in rules:
            if rx.search(name):
                errors.append(f"{name}: its path holds the banned name {label}")
        if Path(name).suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = read_text(repo / name)
        for label, rx in rules:
            for match in rx.finditer(text):
                errors.append(f"{name}:{line_of(text, match.start())}: holds the banned name {label} ({match.group(0)})")
        if name.startswith("Content/Data/") and name.lower().endswith(".sbc"):
            # blank the comments, keeping their newlines, so line numbers stay right
            definitions = COMMENT_RX.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
            for match in PROTOTECH_RX.finditer(definitions):
                errors.append(f"{name}:{line_of(definitions, match.start())}: names a Prototech part; "
                              "Kharak Arsenal uses vanilla parts (public-changes.psd1 RemoveComponents)")
    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip())
        return 2
    errors = check(Path(sys.argv[1]))
    for error in errors:
        print(f"::error::{error}" if "GITHUB_ACTIONS" in os.environ else f"FAIL  {error}")
    if not errors:
        print("Kharak Arsenal ships no banned name and no Prototech part.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
