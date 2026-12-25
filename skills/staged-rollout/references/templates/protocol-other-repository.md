# A stage in another repository

Part of this plan's operating protocol. Read it before preflight when the
stage's `repo` cell names a row of `## Repositories`, and before changing that
table. The rules bind exactly as `PLAN.md`'s own do; the steps and sections
named here without a file are `PLAN.md`'s, and `<slug>` is this plan's slug
(the plan branch is `plan-<slug>`).

Only for a stage whose `repo` cell names a row of `## Repositories` —
repository X below, its clone `../<name>` beside this (home) clone. The steps
of the operating protocol apply except where this file changes them.
`multi_repo.py` is the `staged-rollout` skill's `scripts/multi_repo.py`; every
call runs from the home clone with `--home . --slug <slug> --stage <id>`, prints JSON, and on a
problem exits 1 with a `multi-repo: STOP · <reason>` line. A STOP is a stop:
report the line as it stands. Unattended, record it as a block (*Recording a block*).

- **What lives where.** The plan, the ledger and every `.plan/` write stay in
  the home clone on `plan-<slug>`. The stage's code lives in X: its branch
  `plan-<slug>-s<N>` (`-redo-<K>` for a redo) is cut from X's
  `origin/plan-<slug>`, its worktree is `../<name>-<slug>-s<N>` made from
  `../<name>`, and its PR targets X's `plan-<slug>`. Only bootstrap creates
  X's `plan-<slug>` or adds a `## Repositories` row; a stage never does
  either. The `## Stage locations` section of `LEDGER.md` records, for each
  such stage, its repository, branch and PR (`—` while in flight); only
  `multi_repo.py` writes it.
- **The session stays in the home clone.** It works in X's worktree by
  absolute path (`git -C <worktree> …`) and makes its ledger writes in the
  home clone. Preflight step 0.4's rule that a resumed stage runs inside its
  worktree does not apply to this stage.
- **Every ledger write is a direct commit on the home `plan-<slug>`**,
  pushed at once with the `done` write's race handling (finish step 5): the
  start record, the PR link, the Acceptance evidence, `Actuals:` and
  `Artifacts check:` lines, the row update, any frozen-decision amendment,
  `done`, and blocks. The stage branch in X carries only X's code; nothing in
  X's history touches `.plan/`.
- **Preflight step 0.5 (reconcile).** For each stage in another repository,
  `multi_repo.py pr-state` gives its location and, when a PR is recorded, the
  PR's `state` and `merged` after checking it is X's PR from the stage branch
  into X's `plan-<slug>`. Read the buckets from that: a `doing` row whose PR
  is `merged` heals to `done`; a `done` row whose PR is not merged is drift;
  this session's own `todo` stage with a branch already (a record, or
  `pr-state` naming a branch) is the crashed-attempt case; another stage's
  branch with no merged PR is a live sibling. A STOP — no clone, a mismatched
  `origin`, a PR on another base, or a PR lookup that failed — is drift: it
  is never read as merged or not merged. Reconcile X's worktrees from
  `git -C ../<name> worktree list --porcelain`, only branches matching
  `plan-<slug>-s*`, by the same rule.
- **Step 1 (read scope).** The stage file's `## Artifacts` paths are paths in
  X. *Decisions in force* reads X's `DECISIONS.md` (at X's root, and in an
  artifact's parent folders in X) when it exists. Home's decisions document
  covers only home paths.
- **Step 3 (dependency gate).** A `depends` stage in another repository is
  merged when `multi_repo.py pr-state --stage <its id>` reports
  `merged: true`; no recorded PR, or a STOP, fails the gate. A home
  dependency is checked as written. Because the stage branch is cut from X's
  freshly fetched `origin/plan-<slug>`, a dependency merged there is in it.
- **Step 4 (branch and worktree).** Run `multi_repo.py start` (`--redo <K>`
  for a redo) — never `git worktree add` by hand or the harness's own
  mechanism, so the record and the worktree cannot disagree. It checks the
  clone is there, is a git repository and has an `origin` matching the row's
  `url`; fetches X; stops when X's local `plan-<slug>` has diverged from
  `origin/plan-<slug>`; cuts the branch (or resumes the one the stage
  already has, local or on origin, with its worktree); and writes the stage's
  `## Stage locations` row. Its JSON names `worktree`, `branch` and `base`.
  Commit `.plan/LEDGER.md` on the home `plan-<slug>`
  (`chore(plan): S<N> starts in <name>`) and push.
- **The finish runs by hand.** `finish.py` refuses this stage, so before
  the finish read `.plan/protocol-by-hand.md` and follow its *Finish by hand*
  with `PLAN.md`'s step 7, changed as below. The preflight still runs as the
  script.
- **Finish steps 1–3.** Run the Acceptance checks in X's worktree. When S0's
  *Starting state* has a block for X, compare against that block. Run the
  Artifacts check from X's worktree with the home stage file:
  `python3 <skill>/scripts/artifacts_check.py --stage-file <home
  clone>/.plan/<stage file> --base origin/plan-<slug>`, where `<skill>` is
  the `staged-rollout` skill's folder; the base is X's. Write the evidence,
  the row update and any frozen-decision amendment in the home clone, and
  commit them there; step 3's search for an old value runs there too.
- **Finish step 4.** Commit and push X's code from X's worktree. Open the PR
  into X's `plan-<slug>` with the adapter's `--repo <owner/name>` taken from
  the row's `url`. Then run `multi_repo.py record-pr --pr <url>`, and commit
  and push the ledger at home. The merge offer, `merge: auto` and the sibling
  re-sync check all run in X, against X's `origin/plan-<slug>`; when
  `PSR_DRIVER_MERGES` is set, the driver merges X's PR too, and only the one
  the ledger records. A stage with
  nothing to commit in X has no PR to open. It stops: attended, ask whether
  its `repo` cell is right; unattended, record a block.
- **Finish step 5.** The fast-forward, the estimates check and the `done`
  write happen in the home clone, as written. Teardown runs on X:
  `git -C ../<name> worktree remove ../<name>-<slug>-s<N>`, then
  `git -C ../<name> branch -D plan-<slug>-s<N>`, under the same
  leave-anything-unsure rule. The `## Stage locations` row stays.
- **Recording a block.** Use the before-the-stage-branch-exists case even
  when X's stage branch exists. The row and runbook go directly on the home
  `plan-<slug>`, because no stage branch ever edits the home ledger.
  `.plan/BLOCKED.md` is not needed for such a stage. A stage PR already open
  in X stays open and unmerged.
- **Starting state.** In a plan that changes existing code, S0's *Starting
  state* holds one block per repository a stage changes, home first. Each
  block has its own `Commit:` line, from that repository's
  `origin/plan-<slug>`, and is run in that repository's clone.

## The `## Repositories` table

`repo` = the folder name of that repository's clone beside the home clone
(`../<name>`): one safe path segment — letters, digits, `.`, `_` and `-`,
not starting with `-` or `.`, never `/`, `\`, `:` or `..`. `url` identifies
the repository (compared with the clone's `origin`); it is never a push target
on its own, and a URL carrying userinfo is rejected. `final-merge` is that
repository's own lookup, with the same values as the plan flag. Row order is
the closing order; home always closes last. An empty or absent table is a
single-repository plan. The shared parser and validator is the `staged-rollout`
skill's `scripts/multi_repo.py`.
