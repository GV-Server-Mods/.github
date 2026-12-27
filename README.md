# .github

Pull request checks shared by the GV-Server-Mods repos. Each repo calls a workflow here from its own `.github/workflows`; each check passes or fails by itself.

| Workflow | Checks | Called by |
| --- | --- | --- |
| `model-sources.yml` | every shipped model has its source in the repo ([model-sources](model-sources/README.md)) | mod repos with models |
| `weapons-tests.yml` | the Weapon Studio test suite, `tests/run_studio_tests.js`; a Ship Core group copy gone stale fails only a pull request that changes that copy or its exporter | GVK-Weapons-Pack |
| `weapon-descriptions.yml` | rates of fire and ranges quoted in descriptions match the definitions ([weapon-descriptions](weapon-descriptions/README.md)) | GVK-Weapons-Pack, Kharak-Arsenal |
| `ammo-coverage.yml` | every ammo players can make is in stores and loot, or on a left-out list ([ammo-coverage](ammo-coverage/README.md)) | GVK-Weapons-Pack, GVK-Derelicts |
| `arsenal-public.yml` | Kharak Arsenal ships no other author's name and no Prototech part ([arsenal-public](arsenal-public/README.md)) | Kharak-Arsenal |

The checks run on GitHub's runners, with no game install and no access to private repos other than the caller. So GVK-Weapons-Pack's C# unit tests (they compile against the game's assemblies) and gvk-server-config's block-owner check (it reads the game's own blocks, the Workshop mods and the season world) stay on the dev PC.

A workflow that takes the `org-ref` input reads its script from that branch here (default `main`), to try a change before it merges.

## A change in two repos

The ammo check, the description check (for Kharak-Arsenal) and the Weapon Studio tests also read a second repo. They read its `main`, with its branch of the same name as the pull request's branch merged in ([paired-branch](paired-branch/README.md)). So:

1. Give the two branches the same name.
2. Push both branches before opening either pull request. If one was checked too soon, push the other branch, then re-run its failed check.
3. Merge the half the other one needs first, then the other right after: a new ammo's stores and loot (GVK-Derelicts) before the ammo (GVK-Weapons-Pack), but a removed ammo before its stores and loot. In that order `main` still passes between the two merges.

## Failures and warnings

A check fails when the change is wrong. Housekeeping is a yellow warning on the run, and the check passes: a left-out, accepted-mismatch or model-source line that no longer applies, a model changed without its source, and a stale Ship Core group copy on a pull request that didn't change it.

## Changing a check

- Put a new workflow on `main` here before a repo calls it: a call to a missing workflow fails with "workflow file issue".
- After a fix here, "Re-run failed jobs" keeps the old workflow file. Use "Re-run all jobs", or push to the pull request.
