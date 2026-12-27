"""Read another repo as its main will be once the pull request's paired branch there is merged too.

    python3 merge.py <checkout of that repo's main, with full history>

A change split over two repos uses the same branch name in both. Takes the branch from HEAD_REF and HEAD_REPO (the
pull request's branch and the repo it's in) and GITHUB_REPOSITORY. Keeps main for a fork, a run that isn't a pull
request, a repo without that branch, or a branch main already holds. README.md beside this file says more.
Python 3.8+ and git, nothing else.
"""
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

IDENTITY = ("-c", "user.name=gvk-checks", "-c", "user.email=gvk-checks@localhost")   # git merge needs one


@dataclass
class Reading:
    message: str
    level: str = ""     # a GitHub annotation: "notice", "warning" or none


def git(repo: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", "-C", str(repo), *IDENTITY, *args], capture_output=True, text=True, encoding="utf-8")


def require(repo: Path, *args: str) -> str:
    result = git(repo, *args)
    if result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed in {repo}: {result.stderr.strip()}")
    return result.stdout.strip()


def paired_branch(env: Mapping[str, str]) -> Optional[str]:
    """The pull request's branch, unless it comes from a fork or there is no pull request."""
    if env.get("HEAD_REPO") != env.get("GITHUB_REPOSITORY"):
        return None
    return env.get("HEAD_REF") or None


def use_branch(repo: Path, branch: str) -> Reading:
    """Merge origin's branch into the checkout of main, and say what the check now reads."""
    if require(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise SystemExit(f"{repo} is a shallow checkout: check it out with fetch-depth: 0")
    ref = f"refs/remotes/origin/{branch}"
    if git(repo, "rev-parse", "--verify", "--quiet", ref).returncode:
        return Reading(f"{repo.name}: reading main, it has no branch {branch}")
    if not git(repo, "merge-base", "--is-ancestor", ref, "HEAD").returncode:
        return Reading(f"{repo.name}: reading main, its branch {branch} is already in main")
    merged = git(repo, "merge", "--no-edit", ref)
    if not merged.returncode:
        return Reading(f"{repo.name}: reading main with its branch {branch} merged in", "notice")
    if git(repo, "rev-parse", "--verify", "--quiet", "MERGE_HEAD").returncode:
        raise SystemExit(f"git merge of {branch} failed in {repo}: {merged.stderr.strip()}")
    require(repo, "merge", "--abort")
    require(repo, "checkout", "--quiet", "--detach", ref)
    return Reading(f"{repo.name}: its branch {branch} conflicts with main, reading the branch as it is", "warning")


def main() -> int:
    if len(sys.argv) != 2:
        print((__doc__ or "").strip())
        return 2
    repo = Path(sys.argv[1]).resolve()
    branch = paired_branch(os.environ)
    reading = use_branch(repo, branch) if branch else Reading(f"{repo.name}: reading main")
    print(f"::{reading.level}::{reading.message}" if reading.level else reading.message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
