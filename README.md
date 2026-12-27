# .github

Pull request checks shared by the GV-Server-Mods repos. Each repo calls a workflow here from its own `.github/workflows`; each check passes or fails by itself.

| Workflow | Checks | Called by |
| --- | --- | --- |
| `model-sources.yml` | every shipped model has its source in the repo ([model-sources](model-sources/README.md)) | mod repos with models |
| `weapons-tests.yml` | the Weapon Studio test suite, `tests/run_studio_tests.js` | GVK-Weapons-Pack |
| `weapon-descriptions.yml` | rates of fire and ranges quoted in descriptions match the definitions ([weapon-descriptions](weapon-descriptions/README.md)) | GVK-Weapons-Pack, Kharak-Arsenal |
| `ammo-coverage.yml` | every ammo players can make is in stores and loot, or on a left-out list ([ammo-coverage](ammo-coverage/README.md)) | GVK-Weapons-Pack, GVK-Derelicts |
| `arsenal-public.yml` | Kharak Arsenal ships no other author's name and no Prototech part ([arsenal-public](arsenal-public/README.md)) | Kharak-Arsenal |

The checks run on GitHub's runners, with no game install and no access to private repos other than the caller. So GVK-Weapons-Pack's C# unit tests (they compile against the game's assemblies) and gvk-server-config's block-owner check (it reads the game's own blocks, the Workshop mods and the season world) stay on the dev PC.

A workflow that takes the `org-ref` input reads its script from that branch here (default `main`), to try a change before it merges.
