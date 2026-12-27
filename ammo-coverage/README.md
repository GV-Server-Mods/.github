# Ammo in stores and loot

Fails a pull request when an ammo players can make is missing from the stores or the loot, unless a list says why.

## What fails

- An ammo in GVK_Weapons `Content/Data/AmmoMagazines_*.sbc` that its `Blueprints.sbc` makes, with no StoreItem (`ItemType` Ammo) in GVK_Derelicts `Content/Data/StoreItems/*.xml`, or no item in a GVK_Derelicts `*ContainerTypes*.sbc`, and no line on the left-out list.
- A left-out line that can't be read, or an ammo listed twice.

A left-out line for an ammo that is now in that place, or that GVK_Weapons no longer defines, only warns.

Ammo without a blueprint (Keen's magazines GVK renames "Do Not Use", display-only magazines) can't be made, so the check skips it. Commented-out entries don't count.

It runs on GVK-Weapons-Pack and GVK-Derelicts pull requests, and reads the other repo at `main` with the pull request's [paired branch](../paired-branch/README.md) merged in. A new ammo goes into the stores and loot first, or onto the list, or into both repos on branches of the same name.

## The list

GVK_Weapons `tests/ammo-left-out.txt`, one line per ammo:

```text
Missiles_Siege = stores: siege ammo is made by players only
FlareBox       = both: not decided yet
```

The place is `stores`, `loot` or `both`; the reason after the colon is required.

## Use it

`python check.py <GVK_Weapons folder> <GVK_Derelicts folder>` (Python 3.8+). Tests: `python -m unittest discover ammo-coverage`.
