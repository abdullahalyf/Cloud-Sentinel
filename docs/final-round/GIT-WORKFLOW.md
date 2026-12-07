# Team HECTORS final-round Git workflow

Clone Taseen's fork once. In this clone, `origin` points to the fork.

```sh
git clone https://github.com/irfanulhoquetaseen/Cloud-Sentinel.git
cd Cloud-Sentinel
git checkout final-dev
```

Start each feature from the latest integration branch. Replace `<name>/<feature>` with your branch name, such as `fojle/sdk-adapter`.

```sh
git checkout final-dev
git pull --ff-only origin final-dev
git checkout -b <name>/<feature>
```

Sync daily with a clean working tree. On a private, unpublished feature branch run `git fetch origin && git rebase origin/final-dev`. In Windows PowerShell 5.1, run the two commands on separate lines and continue only if the fetch succeeds. Once a branch is published, use `git fetch origin` followed by `git merge origin/final-dev` to bring it up to date. Never force-push shared branches.

Stage only the files your task needs. Review `git diff --cached` before committing. Never commit `.env` or credentials. Run `python -m pytest -q`, commit your changes, then publish and open a PR on the fork.

```sh
git push -u origin <name>/<feature>
gh pr create --repo irfanulhoquetaseen/Cloud-Sentinel --base final-dev --head <name>/<feature> --fill
```

Work only in Taseen's fork. Open feature PRs into `irfanulhoquetaseen/Cloud-Sentinel:final-dev`. Contributors with write access may merge there once all five required CI checks pass. Zero teammate approvals are required. Until Taseen explicitly authorizes release, never push, sync or merge into either repository's `main`, use GitHub's Sync fork action, or deploy or promote a build to production on Render or Vercel.

Each feature PR stays within its owner’s paths. Put proposed shared settings or API changes in the PR description for Alif and Taseen to land on a `contract/*` branch. Give Taseen proposed updates to team-owned docs, with evidence links or reproduction commands.

When Taseen asks for a status update, Orin uses [OR-1](TASKS-ORIN.md) to report open and merged feature PRs and their five CI results. Taseen uses the report to decide what needs follow-up before release.

**CloudCamp confirmed on 30 Nov 2026:** feature work and pushes to the fork's branches may start now. When the team is ready, between 7 and 14 Dec, Taseen can open a single PR from the fork's `final-dev` to `abdullahalyf/Cloud-Sentinel:main` and use a normal merge commit. Publishing to the official repo and releasing the live demo are separate decisions.
