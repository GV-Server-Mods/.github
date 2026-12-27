# Model source check

Fails a pull request when a mod repo ships a model whose source isn't in the repo.

## What fails

- A model in `Content/Models` has no line in the repo's `Source/model-sources.txt`.
- The Blender file on that line isn't in git, or has no scene named after the model.
- A Python script names a `.blend` file that isn't in git, or holds a path under `C:\Users`.

It also warns, without failing, when a line matches no model any more, and when a pull request changes a model but not its source.

It can't open the models themselves, so it doesn't prove that the Blender file matches the model. Compare them on a PC with Blender before you commit.

## The list

`Source/model-sources.txt` has one line per model or group of models. Names are relative to `Content/Models`, without `.mwm`; `*` matches anything, and it is the only wildcard. LODs and build stages belong to their model, so they need no line. The first line that matches wins.

```text
GVK_AnubisTurret/* = Source/AnubisTurret/AnubisTurret_production.blend
SmallTankWheel*    = script: Source/TrackWheels/scripts/make_small_wheels.py
AWE_*              = other mod: AWE Weapons, by Camina
Cubes/OldBlock     = lost: made in 2021, no source left

[scripts]
out.blend = written by build.py
```

| Source | Use it for |
| --- | --- |
| a `.blend` path | a model exported from that file |
| `script: <path>` | a model a script in this repo makes from another model |
| `repo: <name>` | a model whose source is in another of our repos |
| `other mod: <name, author>` | a model from someone else's mod |
| `lost: <why>` | our own model whose source no longer exists |

Under `[scripts]`, list the `.blend` names that scripts write or that you pass to them, with the reason they aren't in git.

## Use it

Run it on a repo with Python 3.14: `python check.py <repo folder>`. Add `--draft` to print lines for the models that have none.

To check every pull request, add `.github/workflows/model-sources.yml` to the repo:

```yaml
name: Model sources
on:
  pull_request:
permissions:
  contents: read
jobs:
  model-sources:
    uses: GV-Server-Mods/.github/.github/workflows/model-sources.yml@main
```
