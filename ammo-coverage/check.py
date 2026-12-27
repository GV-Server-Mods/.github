"""Check that every ammo GVK_Weapons defines is sold in a store and found in loot, or is on its left-out list.

    python check.py <GVK_Weapons folder> <GVK_Derelicts folder>

Ammo: each AmmoMagazine in GVK_Weapons Content/Data/AmmoMagazines_*.sbc that its Blueprints.sbc makes (the rest, such
as Keen's magazines GVK renames "Do Not Use", can't be made, so no store or loot needs them). Stores: a StoreItem with ItemType Ammo in
GVK_Derelicts Content/Data/StoreItems/*.xml. Loot: an AmmoMagazine item in a GVK_Derelicts ContainerTypes .sbc.
The left-out list is GVK_Weapons tests/ammo-left-out.txt, one line per ammo: "<magazine> = <stores|loot|both>: <why>".
Fails on an ammo missing from stores or loot that the list doesn't leave out, and on a list line that no longer applies.
README.md beside this file says more. Python 3.8+ and nothing else.
"""
import os
import re
import sys
from pathlib import Path

LEFT_OUT = "tests/ammo-left-out.txt"
PLACES = ("stores", "loot")
COMMENT_RX = re.compile(r"<!--.*?-->", re.S)
DEFINITION_RX = re.compile(r"<(AmmoMagazine|Definition)\b[^>]*>(.*?)</\1>", re.S)
ID_RX = re.compile(r"<Id>\s*<TypeId>\s*(?:MyObjectBuilder_)?(\w+)\s*</TypeId>\s*<SubtypeId>\s*([^<\s]+)\s*</SubtypeId>", re.S)
RESULT_RX = re.compile(r'<Result\b[^>]*TypeId="(?:MyObjectBuilder_)?AmmoMagazine"[^>]*SubtypeId="([^"]+)"')
STORE_ITEM_RX = re.compile(r"<StoreItem>(.*?)</StoreItem>", re.S)
TAG_RX = "<{0}>\\s*([^<\\s]+)\\s*</{0}>"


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


def magazines(weapons: Path) -> list:
    """The AmmoMagazine ids the mod defines and has a blueprint for, in file order."""
    blueprints = weapons / "Content" / "Data" / "Blueprints.sbc"
    made = set(RESULT_RX.findall(read(blueprints))) if blueprints.exists() else set()
    found = []
    for path in sorted((weapons / "Content" / "Data").glob("AmmoMagazines_*.sbc")):
        for _, body in DEFINITION_RX.findall(read(path)):
            match = ID_RX.search(body)
            if match and match.group(1) == "AmmoMagazine" and match.group(2) in made and match.group(2) not in found:
                found.append(match.group(2))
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
        found.update(sub for kind, sub in ID_RX.findall(read(path)) if kind == "AmmoMagazine")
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


def check(weapons: Path, derelicts: Path) -> list:
    list_path = weapons / LEFT_OUT
    left_out, errors = parse_left_out(list_path.read_text(encoding="utf-8-sig") if list_path.exists() else "")
    ammo = magazines(weapons)
    if not ammo:
        return [f"no AmmoMagazine found in {weapons / 'Content/Data'}"]
    sold, looted = store_ammo(derelicts), loot_ammo(derelicts)
    if not sold or not looted:
        return [f"no ammo found in GVK_Derelicts {'stores' if not sold else 'loot'} under {derelicts / 'Content/Data'}"]
    for name in ammo:
        missing = {place for place, have in zip(PLACES, (sold, looted)) if name not in have}
        listed, number = left_out.get(name, (set(), 0))
        for place in sorted(missing - listed):
            errors.append(f"{name} is in no GVK_Derelicts {place}: add it there, or to {LEFT_OUT} with the reason")
        for place in sorted(listed - missing):
            errors.append(f"{LEFT_OUT}:{number}: {name} is in {place} now: take {place} off its line")
    for name, (_, number) in left_out.items():
        if name not in ammo:
            errors.append(f"{LEFT_OUT}:{number}: GVK_Weapons defines no ammo {name}: delete the line")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip())
        return 2
    errors = check(Path(sys.argv[1]), Path(sys.argv[2]))
    for error in errors:
        print(f"::error::{error}" if "GITHUB_ACTIONS" in os.environ else f"FAIL  {error}")
    if not errors:
        print("Every GVK_Weapons ammo is in stores and loot, or on its left-out list.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
