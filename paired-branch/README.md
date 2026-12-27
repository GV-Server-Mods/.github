# Paired branch

Lets a change split over two repos pass its checks. A check that reads a second repo takes that repo's `main` and merges into it the branch named like the pull request's branch: what `main` will be once both halves are in.

| The second repo | The check reads |
| --- | --- |
| has no branch of that name | `main` |
| has one that `main` already holds (left over from a merged pull request) | `main` |
| has one with new work | `main` with the branch merged in, and a notice on the run names it |
| has one that conflicts with its `main` | the branch as it is, with a warning |

A pull request from a fork reads `main`.

Any branch of that name is read, related or not, so give unrelated work its own name.

## Use it

Check out the second repo's `main` with `fetch-depth: 0`, then run `python3 merge.py <that folder>` with `HEAD_REF` (`github.head_ref`) and `HEAD_REPO` (`github.event.pull_request.head.repo.full_name`) set. Python 3.8+ and git. Tests: `python -m unittest discover paired-branch`.
