"""Check that every ammo GVK_Weapons defines is sold in a store and found in loot, or is on its left-out list.

    python check.py <GVK_Weapons folder> <GVK_Derelicts folder>

Ammo: each AmmoMagazine in GVK_Weapons Content/Data/AmmoMagazines_*.sbc that its Blueprints.sbc makes (the rest, such
as Keen's magazines GVK renames "Do Not Use", can't be made, so no store or loot needs them). Stores: a StoreItem with ItemType Ammo in
GVK_Derelicts Content/Data/StoreItems/*.xml. Loot: an AmmoMagazine item in a GVK_Derelicts ContainerTypes .sbc.
The left-out list is GVK_Weapons tests/ammo-left-out.txt, one line per ammo: "<magazine> = <stores|loot|both>: <why>".
Fails on an ammo missing from stores or loot that the list doesn't leave out, and on a list line it can't read.
Warns on a list line that no longer applies. README.md beside this file says more. Python 3.8+ and nothing else.
"""
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

LEFT_OUT = "tests/ammo-left-out.txt"
PLACES = ("stores", "loot")
COMMENT_RX = re.compile(r"<!--.*?-->", re.S)
DEFINITION_RX = re.compile(r"<(AmmoMagazine|Definition)\b[^>]*>(.*?)</\1>", re.S)
ID_RX = re.compile(r"<Id>\s*<TypeId>\s*(?:MyObjectBuilder_)?(\w+)\s*</TypeId>\s*<SubtypeId>\s*([^<\s]+)\s*</SubtypeId>", re.S)
ID_WITH_ATTRIBUTES_RX = re.compile(r"<Id\s([^>]*)>")            # <Id Type="..." Subtype="..." />
ATTRIBUTE_RX = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
RESULT_RX = re.compile(r'<Result\b[^>]*TypeId="(?:MyObjectBuilder_)?AmmoMagazine"[^>]*SubtypeId="([^"]+)"')
STORE_ITEM_RX = re.compile(r"<StoreItem>(.*?)</StoreItem>", re.S)
TAG_RX = "<{0}>\\s*([^<\\s]+)\\s*</{0}>"


@dataclass
class Report:
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def read(path: Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig")
    return COMMENT_RX.sub("", text)


def tag(text: str, name: str):
    found = re.search(TAG_RX.format(name), text)
    return found.group(1) if found else None


def ids(text: str) -> List[Tuple[str, str]]:
    """Every (type, subtype) id, written as elements or as attributes."""
    found = ID_RX.findall(text)
    for attributes in ID_WITH_ATTRIBUTES_RX.findall(text):
        named = dict(ATTRIBUTE_RX.findall(attributes))
        if "Type" in named and "Subtype" in named:
            found.append((named["Type"].replace("MyObjectBuilder_", ""), named["Subtype"]))
    return found


def magazines(weapons: Path) -> list:
    """The AmmoMagazine ids the mod defines and has a blueprint for, in file order."""
    blueprints = weapons / "Content" / "Data" / "Blueprints.sbc"
    made = set(RESULT_RX.findall(read(blueprints))) if blueprints.exists() else set()
    found = []
    for path in sorted((weapons / "Content" / "Data").glob("AmmoMagazines_*.sbc")):
        for _, body in DEFINITION_RX.findall(read(path)):
            kind, subtype = next(iter(ids(body)), ("", ""))
            if kind == "AmmoMagazine" and subtype in made and subtype not in found:
                found.append(subtype)
    return found


def store_ammo(derelicts: Path) -> set:
    found = set()
    for path in (derelicts / "Content" / "Data" / "StoreItems").glob("*.xml"):
        for body in STORE_ITEM_RX.findall(read(path)):
            if tag(body, "ItemType") == "Ammo" and tag(body, "ItemSubtypeId"):
                found.add(tag(body, "ItemSubtypeId"))
    return found


def loot_ammo(derelicts: Path) -> set:
    found = set()
    for path in (derelicts / "Content" / "Data").rglob("*ContainerTypes*.sbc"):
        found.update(sub for kind, sub in ids(read(path)) if kind == "AmmoMagazine")
    return found


def parse_left_out(text: str):
    """{magazine: (places, line)} and the errors in the file."""
    entries, errors = {}, []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name, equals, rest = (part.strip() for part in line.partition("="))
        where, colon, why = (part.strip() for part in rest.partition(":"))
        if not equals or not colon or not name or not why or where not in (*PLACES, "both"):
            errors.append(f'{LEFT_OUT}:{number}: write "<magazine> = <stores|loot|both>: <why>"')
        elif name in entries:
            errors.append(f"{LEFT_OUT}:{number}: {name} is listed twice")
        else:
            entries[name] = (set(PLACES) if where == "both" else {where}, number)
    return entries, errors


def check(weapons: Path, derelicts: Path) -> Report:
    list_path = weapons / LEFT_OUT
    left_out, errors = parse_left_out(list_path.read_text(encoding="utf-8-sig") if list_path.exists() else "")
    ammo = magazines(weapons)
    if not ammo:
        return Report([f"no AmmoMagazine found in {weapons / 'Content/Data'}"])
    sold, looted = store_ammo(derelicts), loot_ammo(derelicts)
    if not sold or not looted:
        where = "stores" if not sold else "loot"
        return Report([f"no ammo found in GVK_Derelicts {where} under {derelicts / 'Content/Data'}"])
    report = Report(errors)
    for name in ammo:
        missing = {place for place, have in zip(PLACES, (sold, looted)) if name not in have}
        listed, number = left_out.get(name, (set(), 0))
        for place in sorted(missing - listed):
            errors.append(f"{name} is in no GVK_Derelicts {place}: add it there, or to {LEFT_OUT} with the reason")
        for place in sorted(listed - missing):
            report.warnings.append(f"{LEFT_OUT}:{number}: {name} is in {place} now: take {place} off its line")
    for name, (_, number) in left_out.items():
        if name not in ammo:
            report.warnings.append(f"{LEFT_OUT}:{number}: GVK_Weapons defines no ammo {name}: delete the line")
    return report


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip())
        return 2
    report = check(Path(sys.argv[1]), Path(sys.argv[2]))
    on_github = "GITHUB_ACTIONS" in os.environ
    for warning in report.warnings:
        print(f"::warning::{warning}" if on_github else f"WARN  {warning}")
    for error in report.errors:
        print(f"::error::{error}" if on_github else f"FAIL  {error}")
    if not report.errors:
        print("Every GVK_Weapons ammo is in stores and loot, or on its left-out list.")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
