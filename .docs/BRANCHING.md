# Branching and releases

FormRef is maintained by a small team: one owner, one co-owner, and agents working on their behalf. The model is light: one protected release branch, short work branches, and every change through a pull request.

## The branches

```
main ──●──────────●──────────●─────── always releasable; formcompiler tags v*.*.* at the gated commit
        \        / (merge commit)
         feat/[topic], fix/[topic], docs/[topic], chore/[topic]   short-lived, deleted after merge
```

| Branch | Role | Rules |
| --- | --- | --- |
| `main` | The release branch | Always releasable. CI (`.github/workflows/ci.yml`) must pass before anything lands. No force-push. |
| `feat/[topic]` | New capability | Branch from `main`, pull request back to `main` |
| `fix/[topic]` | Bug fix | Branch from `main`, pull request back to `main` |
| `docs/[topic]` | README, wiki, HASHOUT logs | Branch from `main`, pull request back to `main` |
| `chore/[topic]` | Tooling, scripts, dependencies, CI | Branch from `main`, pull request back to `main` |
| `compile_vX.Y.Z` | The record of what formcompiler built | Created or moved only by the owner's `formai-build`, never by hand |

## Workflow

1. `git switch main && git pull`, then `git switch -c fix/[topic]`.
2. Commit in small steps with Conventional Commits and the version in the summary, for example `fix(board): keep the tab row in view (0.49.1)`. Every commit of nodemode-ai's own work has one author and committer, `nodemode-ai <mackin@nodemode.ai>`; a contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email, and nobody else's commits are re-authored, re-signed, squashed or rebased. No attribution trailer. No emoji in commit messages.
3. Push and open a pull request into `main`.
4. The owner merges with a **merge commit** through `fpush` or `formpr`. Never squash and never rebase-merge.

## Versioning and tags

Versions are semver written with dots, `v0.49.0`, everywhere. The version bump is the last commit of a release, `chore(release): X.Y.Z`, and changes every version site in one commit (the list is on the wiki's Releases page). Tags read `v` and three dot-separated numbers and live on `main` only; formcompiler sets them.

## Releases

FormRef builds nothing for release in this repository. After the release commit lands on `main`, the owner runs `formai-build`, which creates or moves `compile_vX.Y.Z` to that commit and starts formcompiler (`nodemode-dev/formcompiler`). formcompiler waits for CI on that exact commit, builds the macOS, Windows and Linux bundles and the experimental Android APK, and drafts `formref-vX.Y.Z` on its own release page for the owner to publish.

## Wiki

The wiki is edited only in `.docs/wiki/`, never in the GitHub wiki UI; `.github/workflows/wiki.yml` publishes the folder when it changes on `main`. The GitHub wiki must have one page created by hand once before the first publish.

## GitHub settings (one time)

- Default branch: `main`.
- `main`: require a pull request before merging, require the `ci` checks to pass, block force pushes and deletions, allow merge commits.
