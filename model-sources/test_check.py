"""python -m unittest discover model-sources"""
import subprocess
import sys
import tempfile
import unittest
from compression import zstd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check  # noqa: E402

TURRET = "Content/Models/Gun/Turret.mwm"


def blend(*scenes: str) -> bytes:
    return zstd.compress(b"BLENDER17-01v0503" + b"".join(b"SC" + s.encode() + b"\0" for s in scenes))


class CheckTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c",
                        "core.autocrlf=false", *args], check=True, capture_output=True)

    def commit(self, files: dict[str, bytes | str]) -> None:
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode() if isinstance(content, str) else content)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def errors(self) -> list[str]:
        return check.check(self.repo).errors

    def test_listed_model_with_stages_and_lods_passes(self) -> None:
        self.commit({TURRET: "m", "Content/Models/Gun/Turret_BS1_LOD2.mwm": "m", "Source/Gun/Gun.blend": blend("Turret"),
                     check.LIST: "Gun/* = Source/Gun/Gun.blend\n"})
        self.assertEqual(self.errors(), [])

    def test_model_without_a_line_fails(self) -> None:
        self.commit({TURRET: "m"})
        self.assertEqual(self.errors(), [f"{TURRET}: no source listed in {check.LIST}"])

    def test_ignored_source_file_fails(self) -> None:
        self.commit({TURRET: "m", ".gitignore": "*.blend\n", "Source/Gun.blend": blend("Turret"),
                     check.LIST: "Gun/* = Source/Gun.blend\n"})
        self.assertEqual(self.errors(), [f"{TURRET}: its source Source/Gun.blend is not in git"])

    def test_source_without_the_model_fails(self) -> None:
        self.commit({TURRET: "m", "Source/Gun.blend": blend("Barrel"), check.LIST: "Gun/* = Source/Gun.blend\n"})
        self.assertIn("has no scene of that name", self.errors()[0])

    def test_models_from_elsewhere_pass(self) -> None:
        self.commit({TURRET: "m", "Content/Models/Old.mwm": "m", "Content/Models/Copy.mwm": "m",
                     check.LIST: "Gun/* = other mod: AWE Weapons\nOld = lost: made in 2021\nCopy = repo: GVK_Weapons\n"})
        self.assertEqual(self.errors(), [])

    def test_bad_lines_fail_and_stale_lines_warn(self) -> None:
        self.commit({"a.txt": "a", check.LIST: "Gone = Source/Gone.blend\nTurret = somewhere\nTurret\n"})
        report = check.check(self.repo)
        self.assertEqual([e.split(": ")[0] for e in report.errors], [f"{check.LIST}:{n}" for n in (2, 3)])
        self.assertEqual(report.warnings, [f"{check.LIST}:1: `Gone` matches no model, remove the line"])

    def test_only_a_star_is_a_wildcard(self) -> None:
        name = "Nun [GAAL] (Heavy)"
        self.commit({f"Content/Models/{name}.mwm": "m", "Source/Nun.blend": blend(name),
                     check.LIST: "Nun [GAAL]* = Source/Nun.blend\n"})
        self.assertEqual(self.errors(), [])

    def test_names_a_script_builds_pass(self) -> None:
        script = ('n = "x"\nA = f"{n}_LOD.blend"\nB = f"{n}Turret.blend"\nC = n + "_v2.blend"\n'
                  'D = "*_old.blend"\nE = "%s-copy.blend" % n\nF = "{}Gun.blend".format(n)\n')
        self.commit({"Source/build.py": script})
        self.assertEqual(self.errors(), [])

    def test_script_may_name_a_file_with_spaces_or_another_case(self) -> None:
        self.commit({"Source/My Gun.blend": blend("x"), "Source/Barrel.blend": blend("x"),
                     "Source/build.py": 'A = "Source/My Gun.blend"\nB = "barrel.blend"\nC = "Other Gun.blend"\n'})
        self.assertEqual(self.errors(), ["Source/build.py:3: names Gun.blend, which is not in git"])

    def test_script_with_missing_blend_or_local_path_fails(self) -> None:
        script = '"""Reads Doc.blend in C:\\\\Users\\\\me."""\nA = "Frozen.blend"\nB = r"C:\\Users\\me\\x"\nC = "Materials.blend"\n'
        self.commit({"Source/build.py": script})
        self.assertEqual(self.errors(), ["Source/build.py:2: names Frozen.blend, which is not in git",
                                         "Source/build.py:3: points at a folder on one PC: C:\\Users\\me\\x"])

    def test_script_file_listed_as_output_passes(self) -> None:
        self.commit({"Source/build.py": 'A = "out.blend"\n', check.LIST: "[scripts]\nout.blend = written by build.py\n"})
        self.assertEqual(self.errors(), [])

    def test_pull_request_warns_when_only_the_model_changed(self) -> None:
        self.commit({TURRET: "m", "Source/Gun.blend": blend("Turret"), check.LIST: "Gun/* = Source/Gun.blend\n"})
        self.git("checkout", "-q", "-b", "change")
        self.commit({TURRET: "m2"})
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "change")
        report = check.check(self.repo)
        self.assertEqual((report.errors, len(report.warnings)), ([], 1))

    def test_draft_finds_the_file_that_holds_the_model(self) -> None:
        self.commit({TURRET: "m", "Content/Models/X.mwm": "m", "Source/Gun.blend": blend("Turret")})
        self.assertEqual(check.draft(self.repo), ["Gun/Turret = Source/Gun.blend", "X = ?"])


if __name__ == "__main__":
    unittest.main()
