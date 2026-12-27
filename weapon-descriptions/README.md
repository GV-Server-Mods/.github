# Weapon descriptions

Fails a pull request when a block or hand weapon's description quotes a rate of fire or a range its WeaponCore definition doesn't have.

## What fails

The check reads the CoreParts with the Weapon Studio's parser (GVK_Weapons `studio/source_pipeline.js`), so values set by helpers and defaults count. Only these phrasings are read; any other number in a description is left alone:

| Quote | Must equal |
| --- | --- |
| `1,800 rounds a minute`, `600 shots per minute`, `1800 RPM` | `RateOfFire`, or `RateOfFire` x `BarrelsPerShot` |
| `[3000m Auto Range]`, `targets up to 1,500 m away` | the auto range: `MaxTargetDistance`, or the ammo's `MaxTrajectory` when that is 0 |
| `[4000m Manual Range]` | the ammo's `MaxTrajectory` |
| `[900m Range]`, `out to 3,300 m`, `5km range`, `range of 2 km` | either of the two above |

A minimum range (`minimum range of 500 m`) is not read.

Descriptions come from every `Definition` and `PhysicalItem` in `Content/Data/**/*.sbc` that a weapon mounts. It runs on GVK-Weapons-Pack pull requests, and on Kharak-Arsenal pull requests with GVK_Weapons' parser from `main`, the pull request's [paired branch](../paired-branch/README.md) merged in.

## Accepted mismatches

The mod's `tests/description-known.txt` lists a mismatch the owner keeps, one per line: `<SubtypeId>: <quote>`, with the reason after `#`. A line warns once its mismatch is gone.

## Use it

`node check.js <mod folder> [--pipeline <GVK_Weapons folder>]` (Node 18+). Tests: `node weapon-descriptions/test_check.js`.
