"""Tests for check.py: python -m unittest discover ammo-coverage"""
import tempfile
import unittest
from pathlib import Path

import check

MAGAZINES = """<?xml version="1.0" encoding="utf-8"?>
<Definitions>
  <AmmoMagazines>
{}
  </AmmoMagazines>
</Definitions>"""
MAGAZINE = """    <AmmoMagazine>
      <Id><TypeId>AmmoMagazine</TypeId><SubtypeId>{}</SubtypeId></Id>
    </AmmoMagazine>"""
BLUEPRINT = '<Blueprint><Result Amount="1" TypeId="AmmoMagazine" SubtypeId="{}"/></Blueprint>'
STORE_ITEM = """<StoreItem><StoreItemId>Ammo_{0}</StoreItemId><ItemType>Ammo</ItemType>
<ItemSubtypeId>{0}</ItemSubtypeId></StoreItem>"""
LOOT_ITEM = '<Item AmountMin="1" AmountMax="2"><Id><TypeId>AmmoMagazine</TypeId><SubtypeId>{}</SubtypeId></Id></Item>'


class AmmoCoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.weapons, self.derelicts = root / "GVK_Weapons", root / "GVK_Derelicts"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path: Path, text: str, encoding="utf-8"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)

    def make(self, ammo, sold, looted, left_out="", made=None, extra_store=""):
        data = self.weapons / "Content" / "Data"
        self.write(data / "AmmoMagazines_Ship.sbc", MAGAZINES.format("\n".join(MAGAZINE.format(a) for a in ammo)))
        self.write(data / "Blueprints.sbc", "<Definitions>" + "".join(BLUEPRINT.format(a) for a in (ammo if made is None else made)) + "</Definitions>")
        if left_out:
            self.write(self.weapons / check.LEFT_OUT, left_out)
        store = "<StoreItemsContainer>" + "".join(STORE_ITEM.format(a) for a in sold) + extra_store + "</StoreItemsContainer>"
        self.write(self.derelicts / "Content/Data/StoreItems/Store.xml", store, encoding="utf-16")
        self.write(self.derelicts / "Content/Data/GVK-ContainerTypes.sbc",
                   "<Definitions>" + "".join(LOOT_ITEM.format(a) for a in looted) + "</Definitions>")
        report = check.check(self.weapons, self.derelicts)
        self.warnings = report.warnings
        return report.errors

    def test_current_ammo_in_stores_and_loot_passes(self):
        self.assertEqual(self.make(["Gatling", "Cannon"], ["Gatling", "Cannon"], ["Gatling", "Cannon"]), [])

    def test_new_ammo_missing_from_stores_fails(self):
        errors = self.make(["Gatling", "NewShell"], ["Gatling"], ["Gatling", "NewShell"])
        self.assertEqual(len(errors), 1)
        self.assertIn("NewShell is in no GVK_Derelicts stores", errors[0])

    def test_new_ammo_missing_from_loot_fails(self):
        errors = self.make(["Gatling", "NewShell"], ["Gatling", "NewShell"], ["Gatling"])
        self.assertEqual(len(errors), 1)
        self.assertIn("NewShell is in no GVK_Derelicts loot", errors[0])

    def test_left_out_ammo_passes(self):
        left = "NewShell = both: siege ammo, made only by players\nOther = stores: loot only\n"
        self.assertEqual(self.make(["Gatling", "NewShell", "Other"], ["Gatling"], ["Gatling", "Other"], left), [])

    def test_left_out_for_one_place_still_needs_the_other(self):
        errors = self.make(["Gatling", "NewShell"], ["Gatling"], ["Gatling"], "NewShell = stores: siege ammo\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("NewShell is in no GVK_Derelicts loot", errors[0])

    def test_stale_left_out_line_warns(self):
        self.assertEqual(self.make(["Gatling"], ["Gatling"], ["Gatling"], "Gatling = loot: none yet\n"), [])
        self.assertEqual(len(self.warnings), 1)
        self.assertIn("is in loot now", self.warnings[0])

    def test_left_out_line_for_unknown_ammo_warns(self):
        self.assertEqual(self.make(["Gatling"], ["Gatling"], ["Gatling"], "Gone = both: removed\n"), [])
        self.assertEqual(len(self.warnings), 1)
        self.assertIn("defines no ammo Gone", self.warnings[0])

    def test_loot_and_magazine_ids_written_as_attributes_count(self):
        self.make(["Gatling"], ["Gatling", "NewShell"], ["Gatling"])
        data = self.weapons / "Content/Data"
        self.write(data / "AmmoMagazines_Ground.sbc", MAGAZINES.format(
            '<AmmoMagazine><Id Type="MyObjectBuilder_AmmoMagazine" Subtype="NewShell" /></AmmoMagazine>'))
        self.write(data / "Blueprints.sbc", BLUEPRINT.format("Gatling") + BLUEPRINT.format("NewShell"))
        self.write(self.derelicts / "Content/Data/Extra-ContainerTypes.sbc",
                   '<Item><Id Subtype="NewShell" Type="AmmoMagazine"/></Item>')
        self.assertEqual(check.check(self.weapons, self.derelicts).errors, [])

    def test_bad_left_out_line_fails(self):
        errors = self.make(["Gatling", "NewShell"], ["Gatling"], ["Gatling"], "NewShell = both\n")
        self.assertTrue(any("write" in e for e in errors), errors)

    def test_magazine_without_blueprint_is_ignored(self):
        self.assertEqual(self.make(["Gatling", "DoNotUse"], ["Gatling"], ["Gatling"], made=["Gatling"]), [])

    def test_ammo_only_in_a_comment_is_not_sold(self):
        errors = self.make(["Gatling", "NewShell"], ["Gatling"], ["Gatling", "NewShell"],
                           extra_store="<!--" + STORE_ITEM.format("NewShell") + "-->")
        self.assertEqual(len(errors), 1)
        self.assertIn("NewShell is in no GVK_Derelicts stores", errors[0])

    def test_missing_stores_folder_fails_instead_of_passing(self):
        self.make(["Gatling"], ["Gatling"], ["Gatling"])
        (self.derelicts / "Content/Data/StoreItems/Store.xml").unlink()
        self.assertIn("no ammo found", check.check(self.weapons, self.derelicts).errors[0])


if __name__ == "__main__":
    unittest.main()
