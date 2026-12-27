# Kharak Arsenal public content

Fails a Kharak-Arsenal pull request when the mod would ship another author's name or a Prototech part.

## What fails

- A text file git tracks under `Content/` or `CoreParts/`, or the name of any file or folder there, holds a name from the repo's `tests/banned-names.txt`.
- A definition in `Content/Data/*.sbc` names anything Prototech (a component, a grind result, a blueprint part). Comments don't count.

Models, textures and audio are binary, so only their names are checked. CoreParts may still name Keen's Prototech blocks, such as the Prototech battery in a target list: those aren't parts of the gun.

## The list

`tests/banned-names.txt`, one name per line, any case. A plain line matches anywhere, also inside ids (`ARYX` catches `ARYXRailgun`). For a name that is also part of common words, write a regex: `re:(?<![a-z])AWE(?![a-z])` catches AWE but not "awesome".

## Use it

`python check.py <Kharak-Arsenal folder>` (Python 3.8+ and git). Tests: `python -m unittest discover arsenal-public`.
