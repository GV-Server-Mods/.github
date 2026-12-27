"""Tests for check.py: python -m unittest discover arsenal-public"""
import subprocess
import tempfile
import unittest
from pathlib import Path

import check

BANNED = "ARYX\nre:(?<![a-z])AWE(?![a-z])  # not awesome\nRailgun_Charge\n"
BLOCK = """<Definitions>
  <!-- grind gives PrototechFrameScrap on Kharak; not here -->
  <Definition>
    <Id><TypeId>ConveyorSorter</TypeId><SubtypeId>KharakArsenal_Gun</SubtypeId></Id>
    <DisplayName>Gun</DisplayName>
    <Description>An awesome gun.</Description>
    <Components>
      <Component Subtype="SteelPlate" Count="10"/>
{}
    </Components>
  </Definition>
</Definitions>
"""


class ArsenalPublicTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, name: str, text: str):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", name], check=True)

    def make(self, component="", cs='PartName = "Gun",'):
        self.add(check.BANNED, BANNED)
        self.add("Content/Data/CubeBlocks/CubeBlocks_Gun.sbc", BLOCK.format(component))
        self.add("CoreParts/Gun.cs", cs)
        return check.check(self.repo)

    def test_clean_mod_passes(self):
        self.assertEqual(self.make(), [])

    def test_banned_name_in_coreparts_fails(self):
        errors = self.make(cs='PartName = "ARYX Gun",')
        self.assertEqual(len(errors), 1)
        self.assertIn("CoreParts/Gun.cs:1: holds the banned name ARYX", errors[0])

    def test_banned_name_inside_an_id_fails(self):
        self.assertEqual(len(self.make(cs='SubtypeId = "AryxRailgun",')), 1)

    def test_regex_name_skips_common_words(self):
        self.assertEqual(self.make(cs='// awesome drawer\nPartName = "Gun",'), [])
        self.assertEqual(len(self.make(cs='PartName = "AWE Gun",')), 1)

    def test_banned_sound_fails(self):
        self.assertEqual(len(self.make(cs='FiringSound = "Railgun_Charge",')), 1)

    def test_banned_name_in_a_file_name_fails(self):
        self.make()
        self.add("Content/Models/ARYX_Gun/Gun.mwm", "binary")
        errors = check.check(self.repo)
        self.assertEqual(len(errors), 1)
        self.assertIn("its path holds the banned name ARYX", errors[0])

    def test_untracked_or_unshipped_files_are_ignored(self):
        self.make()
        (self.repo / "Content/Data/Untracked.sbc").write_text("ARYX", encoding="utf-8")
        self.add("tools/notes.txt", "ARYX")
        self.assertEqual(check.check(self.repo), [])

    def test_prototech_component_fails(self):
        errors = self.make(component='      <Component Subtype="PrototechFrame" Count="1"/>')
        self.assertEqual(len(errors), 1)
        self.assertIn("CubeBlocks_Gun.sbc:9: names a Prototech part", errors[0])

    def test_prototech_in_a_comment_is_ignored(self):
        self.assertEqual(self.make(component="      <!-- was PrototechFrame -->"), [])

    def test_missing_banned_list_fails(self):
        self.add("CoreParts/Gun.cs", "")
        self.assertIn("is missing", check.check(self.repo)[0])


if __name__ == "__main__":
    unittest.main()
