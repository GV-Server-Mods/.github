"""Check that a mod repo holds the source of every model it ships.

    python check.py [repo folder] [--draft]

Fails when a tracked .mwm has no line in Source/model-sources.txt, when that line's file is missing from git or
doesn't hold the model, when a script names a .blend that isn't in git, or when a script holds a C:\\Users path.
Warns when a pull request changes a model but not its source. --draft prints lines for the models with none yet.
README.md beside this file describes the list. Needs Python 3.14 (Blender files are zstd) and git, nothing else.
"""
import argparse
import ast
import fnmatch
import re
import subprocess
import sys
from compression import zstd
from dataclasses import dataclass, field
from pathlib import Path

LIST = "Source/model-sources.txt"
MODELS = "Content/Models/"
KINDS = ("script", "repo", "other mod", "lost")            # "= <kind>: <details>"; anything else is a .blend path
ASSET_LIBRARIES = {"Materials.blend", "SEUT.blend"}        # installed with SEUT, never in a repo
STAGE_RX = re.compile(r"(_BS\d+)?(_LOD\d+)?\.mwm$", re.IGNORECASE)
SCENE_RX = re.compile(rb"SC([\w .-]{2,250})\0")
BLEND_RX = re.compile(r"[\w.-]+\.blend\b")
USER_PATH_RX = re.compile(r"[A-Za-z]:[\\/]+Users[\\/][^\"'\n]*", re.IGNORECASE)
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


@dataclass
class Entry:
    pattern: str
    kind: str       # "blend" or one of KINDS
    detail: str
    line: int
    used: bool = False


@dataclass
class SourceList:
    models: list[Entry] = field(default_factory=list)
    script_files: dict[str, str] = field(default_factory=dict)      # .blend names scripts may use -> why
    errors: list[str] = field(default_factory=list)


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed in {repo}: {result.stderr.strip()}")
    return result.stdout


def tracked_files(repo: Path) -> list[str]:
    return [f for f in git(repo, "ls-files", "-z").split("\0") if f]


def model_name(path: str) -> str:
    """Content/Models/A/B_BS1_LOD2.mwm -> A/B: one name for a model, its build stages and its LODs."""
    return STAGE_RX.sub("", path.removeprefix(MODELS))


def parse_list(text: str) -> SourceList:
    result = SourceList()
    section = "models"
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            section = line.strip("[]").strip().lower()
            continue
        left, equals, right = (part.strip() for part in line.partition("="))
        if not equals or not left or not right:
            result.errors.append(f"{LIST}:{number}: expected `<name> = <source>`, got `{line}`")
        elif section == "scripts":
            result.script_files[left] = right
        else:
            kind, colon, detail = (part.strip() for part in right.partition(":"))
            if colon and kind in KINDS and detail:
                result.models.append(Entry(left, kind, detail, number))
            elif right.endswith(".blend"):
                result.models.append(Entry(left, "blend", right, number))
            else:
                result.errors.append(f"{LIST}:{number}: `{right}` is neither a .blend nor `<kind>: <details>` "
                                     f"with a kind of {', '.join(KINDS)}")
    return result


def scene_names(blend: Path) -> set[str]:
    data = blend.read_bytes()
    if data.startswith(ZSTD_MAGIC):
        data = zstd.decompress(data)
    return {name.decode().lower() for name in SCENE_RX.findall(data)}


def find_entry(entries: list[Entry], name: str) -> Entry | None:
    return next((e for e in entries if fnmatch.fnmatchcase(name.lower(), e.pattern.lower())), None)


def check_models(repo: Path, files: list[str], sources: SourceList) -> list[str]:
    errors = []
    tracked = set(files)
    scenes: dict[str, set[str]] = {}
    for name in sorted({model_name(f) for f in files if f.startswith(MODELS) and f.lower().endswith(".mwm")}):
        entry = find_entry(sources.models, name)
        if entry is None:
            errors.append(f"{MODELS}{name}.mwm: no source listed in {LIST}")
            continue
        entry.used = True
        if entry.kind not in ("blend", "script"):
            continue
        if entry.detail not in tracked:
            errors.append(f"{MODELS}{name}.mwm: its source {entry.detail} is not in git")
        elif entry.kind == "blend":
            if entry.detail not in scenes:
                scenes[entry.detail] = scene_names(repo / entry.detail)
            if name.rsplit("/", 1)[-1].lower() not in scenes[entry.detail]:
                errors.append(f"{MODELS}{name}.mwm: {entry.detail} has no scene of that name")
    errors += [f"{LIST}:{e.line}: `{e.pattern}` matches no model, remove the line" for e in sources.models if not e.used]
    return errors


def script_strings(tree: ast.Module) -> list[tuple[int, str]]:
    """Every string in the code but docstrings, with its line."""
    docstrings = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]


def check_scripts(repo: Path, files: list[str], sources: SourceList) -> list[str]:
    errors = []
    known = {f.rsplit("/", 1)[-1] for f in files} | ASSET_LIBRARIES | set(sources.script_files)
    for path in (f for f in files if f.endswith(".py")):
        try:
            tree = ast.parse((repo / path).read_text(encoding="utf-8-sig"))
        except SyntaxError as e:
            errors.append(f"{path}:{e.lineno}: Python can't read this script: {e.msg}")
            continue
        for line, text in script_strings(tree):
            errors += [f"{path}:{line}: names {name}, which is not in git" for name in BLEND_RX.findall(text)
                       if name not in known and not name.startswith(".")]
            errors += [f"{path}:{line}: points at a folder on one PC: {match}" for match in USER_PATH_RX.findall(text)]
    return errors


def changed_files(repo: Path) -> set[str]:
    """What a pull request changes: GitHub checks out its merge commit, whose first parent is the base branch."""
    if len(git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) != 3:
        return set()
    return {f for f in git(repo, "diff", "--name-only", "-z", "HEAD^1", "HEAD").split("\0") if f}


def check_changes(changed: set[str], sources: SourceList) -> list[str]:
    warnings = []
    for name in sorted({model_name(f) for f in changed if f.startswith(MODELS) and f.lower().endswith(".mwm")}):
        entry = find_entry(sources.models, name)
        if entry and entry.kind in ("blend", "script") and entry.detail not in changed:
            warnings.append(f"{MODELS}{name}.mwm changed, but its source {entry.detail} didn't. Is the source saved?")
    return warnings


def check(repo: Path) -> Report:
    files = tracked_files(repo)
    list_path = repo / LIST
    sources = parse_list(list_path.read_text(encoding="utf-8-sig") if list_path.is_file() else "")
    errors = sources.errors + check_models(repo, files, sources) + check_scripts(repo, files, sources)
    return Report(errors, check_changes(changed_files(repo), sources))


def draft(repo: Path) -> list[str]:
    files = tracked_files(repo)
    list_path = repo / LIST
    listed = parse_list(list_path.read_text(encoding="utf-8-sig") if list_path.is_file() else "").models
    owners: dict[str, list[str]] = {}
    for blend in (f for f in files if f.endswith(".blend")):
        for scene in scene_names(repo / blend):
            owners.setdefault(scene, []).append(blend)
    lines = []
    for name in sorted({model_name(f) for f in files if f.startswith(MODELS) and f.lower().endswith(".mwm")}):
        if find_entry(listed, name) is None:
            lines.append(f"{name} = {' or '.join(owners.get(name.rsplit('/', 1)[-1].lower(), ['?']))}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that a mod repo holds the source of every model it ships.")
    parser.add_argument("repo", nargs="?", default=".", type=Path)
    parser.add_argument("--draft", action="store_true", help="print list lines for the models with none yet")
    args = parser.parse_args()
    if args.draft:
        print("\n".join(draft(args.repo)))
        return 0
    report = check(args.repo)
    for warning in report.warnings:
        print(f"::warning::{warning}")
    for error in report.errors:
        print(f"::error::{error}")
    print(f"{len(report.errors)} problems, {len(report.warnings)} warnings")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
