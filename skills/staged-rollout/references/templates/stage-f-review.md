# SF — Plan review

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Frozen decisions + Operating protocol) and
> `.plan/LEDGER.md`. This is the one stage exempt from the read-scope rule, and
> what it reads depends on which run this is:
>
> - **First pass** — the *entire* ledger: every note, gotcha, shortcut, and
>   known gap, not just what this stage depends on.
> - **Redo** (this stage re-run from the top after a fix; its own ledger notes
>   already hold a `Coverage` list) — only: the plan file, the first pass's
>   loose-end list with its outcomes, the notes blocks of the `Fix:` stages
>   added since, and every stage whose notes block is missing from the
>   `Coverage` list or changed since the first pass read it. A block changed
>   when `git diff <sha> -- .plan/LEDGER.md` touches it, `<sha>` being the
>   `Read at` commit in the `Coverage` list. The other stages' notes are not
>   re-read.
>
> Follow the protocol, including the finish protocol.
>
> Also read the `DECISIONS.md` format spec, `decisions-format.md`:
> `.plan/decisions-format.md` when the plan carries a copy, otherwise the
> plugin's `skills/staged-rollout/references/decisions-format.md`. It defines
> the keep rule, the entry and ADR shapes, where the record lives and the
> pointer line — this file does not restate them.

## Goal

Close the plan out twice over. First, catalog every loose end the plan
accumulated and sort each into one of the outcomes below. Second, on a clean
pass only, write the lasting record — the decisions worth keeping, the README,
the pointer line — so what the plan settled survives `.plan/` being deleted at
closeout. This stage writes documentation only; it never writes product code,
and it never adds a stage — the one exception is a capped, user-approved
**fix** (below).

## Steps

### Loose ends

- [ ] **First pass:** read every ledger row's notes end to end; list every
  loose end, gotcha, shortcut, and known gap surfaced across all stages.
  **Redo:** carry the first pass's loose-end list and outcomes forward, and
  read only the redo scope in the header — the fix stages' notes blocks and any
  stage whose notes block is missing from the `Coverage` list or changed
  since its `Read at` commit (the header gives the `git diff` test; ignore
  this stage's own block in the diff). Add the new loose ends and extend the `Coverage` list for the blocks
  read.
- [ ] Read `PLAN.md` › Requirements › Out of scope as well: a **dated
  follow-up** recorded there at bootstrap (a wait measured in days, which is
  never a stage) is a loose end to list here.
- [ ] Every `Artifacts check: outside: <paths>` line in the notes is a loose
  end too. Judge it against that stage's Goal and the Outcome: a routine
  touch (a shared helper, a fixture) is **accepted, won't fix** with its
  one-line reason; work of a different kind than the stage was for is drift,
  and is parked like any other loose end.
- [ ] **Risk evidence.** List each stage whose `## Artifacts` backticked paths
  match a risk path, as `references/risk-paths.md` defines it (the plugin's
  `skills/staged-rollout/references/risk-paths.md`, plus any `Risk paths:` line
  in `PLAN.md`; the list is not restated here). For each, read its ledger
  notes for **targeted evidence**: a command and its pasted output that
  exercises the risky change — a test of the changed contract, a migration dry
  run, a scan. A passing generic suite that never touches the change is not
  targeted. A stage with none is a **loose end** (name the stage, the risk path
  and the missing check); a stage with some needs no entry. Same read scope as
  the first step: on a redo, recheck only the stages whose notes blocks are
  missing from the `Coverage` list or changed since it was written. A missing
  check is resolved like any loose end; it becomes a `Fix:` stage only under
  the fix rule below.
- [ ] Run `python3 .plan/parked.py repair`: it moves back any entry that
  landed under `## Proposed issue set`, which the analysis below overwrites.
  Then read `.plan/PARKED.md` › `## Entries`: the work earlier stages parked.
  An entry, and the `#### Parked` line in a stage's notes block it came
  from, is already recorded, so it is not a loose end to resolve again; the
  analysis below reads it.
- [ ] For each loose end, resolve it into exactly one outcome:
  - **Parked** — work that belongs in its own ticket or in a later plan of
    the programme (the programme index, `PROGRAMME.md` at the repository root,
    names it), including a **dated follow-up** for a wait measured in days,
    whose entry states the **date**, the **exact check** to make, the **pass
    condition** (with the basis for its threshold) and the **action on
    failure**; nothing is scheduled. Write it as a self-contained entry, in
    `.plan/PARKED.md`'s shape, and add it with `python3 .plan/parked.py
    append --file <entry.md>`, never by hand (finish step 5), on this
    stage's branch: `SF` runs after every other stage, so nothing else
    appends while it works, and the analysis below must see its entries. A
    redo appends only the loose ends it adds. **This stage files no issue, in
    any mode**: `/plan-close` files the set the analysis proposes, after a
    person's yes. A plan with no `PARKED.md` (scaffolded before it existed)
    records these under a `closeout will list` heading in this stage's
    ledger notes instead, as before.
  - **Accepted, won't fix** — write a one-line reason in the ledger so the
    gap is a decision, not a surprise.
  - **Exception — a fix.** Never a feature. A fix names the requirement,
    failing Done check or regression it repairs, and is made only with the
    user present and saying yes, each with its own verification. Fix stages
    are titled `Fix: …`; keep a `#### Fixes` list in this stage's ledger notes
    — one line per fix — because it is the durable count. **At most 3 per
    plan: a fourth fix is a hard stop in every mode.**
    - *How a fix runs.* This stage's own PR lands what it found, so the
      catalogue of loose ends is kept: the `Fix:` stage passes the scope
      referee (`PLAN.md`, *Adding a stage*), then its index row is placed
      **before SF** (a new stage has an index row, a ledger row and a stage
      file under an unused plain ID; run the plugin's
      `skills/staged-rollout/scripts/renumber_stages.py --slug <slug>`, so the
      numbers stay in running order and SF stays last), SF's `depends` extended to it, and
      SF's row set back to `todo`. The fix runs as an ordinary stage; this
      stage then re-runs **from the top** as a redo, with the narrower read scope
      in the header.
    - *Documentation waits.* A pass that adds a fix writes none of the
      Decision triage, Parked work analysis and README steps below — they run
      only on a clean pass, the redo that finds nothing to fix.
    - *Unattended.* Unattended, this stage stops and asks: it records a block
      through the plan's *Recording a block* path instead of adding the fix —
      unless the plan runs to the end (the next step).
- [ ] **`run: to-end` — one fix round.** Only when `PLAN.md`'s plan flags line
  carries `run: to-end`; it then replaces the fix exception above, unattended
  included, and adds no stage. A plan without it skips this step and keeps the
  rule above. The scripts are the plugin's
  `skills/staged-rollout/scripts/run_review.py`; `<run base>` is the default
  branch.
  1. **Findings.** Review the whole diff of the run (`git diff <run base>...HEAD`)
     and write every finding to `.plan/findings.md`, one `## Finding: <title>`
     each, with `- Kind:` (`defect`, `design`, `taste` or `default`),
     `- Paths:` (backticked), `- Introduced:` (`run`, or `before` when it
     predates the plan) and `- Where to look:`. A cold-read miss from the
     `cold-read: decision cards` step below is a finding too, its `Paths:`
     naming the source file to fix.
  2. **Sort.** Run `run_review.py fix-round --plan-dir .plan --base <run base>`.
     It lists the fixable findings and the raise-only ones with why. Exit `3`
     means no fix is made: more fixable findings than the rework limit ("needs
     rework"), or no `run: to-end`.
  3. **One fix round.** Note the commit (`git rev-parse HEAD`), then dispatch
     one subagent on a cheaper model than this stage's, given only the fixable
     findings, to fix them, one commit each. One round: what it leaves unfixed
     is raised, never retried.
  4. **Check the round.** Run `run_review.py fix-check --plan-dir .plan --base
     <run base> --since <that commit>`. Exit `3` voids the round: `git reset
     --hard <that commit>` (the commits are this branch's own and unpushed) and
     raise every fixable finding as "needs rework".
  5. **Second review.** Note the commit again, then dispatch a fresh subagent on
     this stage's model, told it only raises: it reads the fixes and the code
     they touch while you re-run every check the stages' Acceptance names. A
     finding it makes is appended to `.plan/findings.md` with `- Round:
     second`. Run `run_review.py second-review --plan-dir .plan --since <that
     commit>`; exit `3` means it changed a file: revert that change and raise
     it.
  6. **Outcomes.** Give every finding an `- Outcome:` line, `fixed <commit>` or
     `raised: <why>`, and commit `.plan/findings.md`. The driver's run review
     lists them under *Review findings*. A raised finding is resolved like any
     loose end (parked or accepted, won't fix).
- [ ] Write one coverage line per stage notes block into this stage's own
  ledger notes, under a `Coverage` heading: `<stage id> — <n loose ends found |
  none>`. A stage whose notes you did not read has no line, so the lines are
  the proof the first pass read every block. Start the list with a
  `Read at: <short commit SHA>` line, the plan branch's `HEAD` when the ledger
  was read, so a redo can tell which blocks changed since.
- [ ] Confirm no loose end was dropped: every item from the first step maps
  to exactly one of the outcomes above, and every stage with a notes block has
  a coverage line. A missing line is a failure: read that stage's notes, add
  its line, and resolve what it surfaces before moving on.

- [ ] **`cold-read: decision cards`** — only when `.plan/RUN-REVIEW.md`
  exists (a `run: to-end` plan). Run the plugin's
  `skills/staged-rollout/scripts/run_review.py check --plan-dir .plan`, then
  dispatch a fresh subagent given only `.plan/RUN-REVIEW.md` and this rule:
  every side-by-side reads "I built A and B. You need to decide which to
  keep.", then says exactly where to look for each, what each changes, the
  recommendation and how to answer; every blocker and default says where to
  look. It reports each card it could not act on from the text alone. Under
  `run: to-end`, run this step before the fix round: each miss is a finding
  and is fixed in that round, counted against its rework limit. Every
  miss is a loose end, **fixed at its source** — the stage's
  `.plan/defaults/S<N>.md`, its ledger notes or `BLOCKED.md` section, or, for
  a fault in the generator, parked work — **never by editing
  `RUN-REVIEW.md`**, which the driver regenerates. A rejected card that
  touches a frozen decision, a risk path or a shared contract is not
  reworded into a passing one: leave it rejected and raise it.

### Decision triage

Runs only on a clean pass — no fix added by this run of the stage. If the
loose-end step added a fix, skip this section and the two after it, record the
fix and stop at the finish protocol. The `run: to-end` fix round adds no fix
stage: its pass carries on here once the second review is done.

- [ ] **Find the target.** Adopt what the repository already has, per the
  spec's *Where it lives*: an existing ADR folder takes the ADRs, an existing
  current-decisions document takes the entries, and `DECISIONS.md` at the
  repository root is created only when neither exists. If `PLAN.md`'s
  requirements or frozen decisions already record the target, use it. When
  the choice is ambiguous, it joins the batch below as one more question —
  unattended, it is a hard stop for this step only: record it as a loose end
  and write no decisions.
- [ ] **Propose an outcome for every frozen decision** in `PLAN.md`, applying
  the spec's keep rule (kept when someone could plausibly undo it unknowingly,
  when it took a spike, review or real alternatives to settle, or when the code
  does not make it obvious): **drop**, **an entry** in the target, or **an
  ADR** (which also gets an entry linking it). The fixed protocol entries —
  the git strategy, worktree strategy and final review stage — belong to the
  method, not the project: leave them out. Write each proposal as one line:
  decision id, outcome, target path, and for an entry or ADR the rule as it
  will read.
- [ ] **Get the list approved — in one batch.** Attended: put the whole list to
  the user in a single ask, recommended outcomes first, and apply their
  answer. Unattended: apply your own proposals; the list goes into the
  plan→main PR body at closeout, and merging that PR is the approval.
- [ ] **Write the approved outcomes**, to the spec's shapes: entries under the
  area whose `Paths:` cover them (adding an area when none does), ADRs in the
  target folder's own format and numbering. Edit or delete an existing entry
  a decision replaces — never mark it superseded.
- [ ] **Record the list in this stage's ledger notes** under a heading that
  reads exactly `#### Kept decisions`, one line per frozen decision:
  `<id> — <drop | entry | ADR> — <target path, or the reason it was dropped>`,
  then one line saying how it was approved (`approved by <who> on <date>`, or
  `applied unattended — merging the plan→main PR approves it`). Closeout
  copies this list into the plan→main PR body.

### Parked work analysis

Clean pass only, beside the decision triage: a pass that adds a fix skips
it, so a `Fix:` redo does not run it twice. It proposes; it files nothing.
Skip it when the plan has no `.plan/PARKED.md`.

- [ ] **Dispatch one subagent** on this stage's own `model` and `effort` from
  the stage index, never a heavier one for a long list. Its brief is
  `.plan/parked-analysis.md` (the plugin's
  `skills/staged-rollout/references/templates/parked-analysis.md` when the
  plan carries no copy): "Read `<that path>` and do exactly what it says."
  It rewrites `## Proposed issue set` in `.plan/PARKED.md` from scratch: each
  proposed issue lists the entries it absorbs, their shared cause and its
  links, a parent carries its design in full, and a plan-sized cluster is a
  tracking issue for a later plan with its draft `/plan-stages` outcome
  line.
- [ ] **Commit `.plan/PARKED.md`** on this stage's branch, parents' designs
  and all, in one commit. Its `### For the closeout Lessons` lines are read
  by `/plan-close` as Lessons evidence.

### README, pointer line and cold reader

Clean pass only, as above.

- [ ] **Update the README** — the repository's, or the module's own doc when
  the plan changed one module — so it describes what the plan built: how to
  use it, how to test it, where its parts live. Only what a reader needs once
  `.plan/` is gone; no stage history.
- [ ] **Add the pointer line** to the repository's agent instructions file
  (`CLAUDE.md`, `AGENTS.md` or the equivalent), worded as in the spec's *The
  pointer line* and naming the adopted document when that is the target. Skip
  it when the file already carries one, or when the triage kept nothing and
  no decisions document exists. Under `run: to-end`, for a `CLAUDE.md` or an
  `AGENTS.md`, never write it by hand: run the plugin's
  `skills/staged-rollout/scripts/critical_paths.py pointer --file <the file>
  --doc <the document>` (both from the repository's root; add `--repo <this
  stage's worktree>` when the shell is not in it), and change nothing
  else in that file, since the driver merges this stage only when that line is
  the file's whole change and names `DECISIONS.md` or the document on
  `PLAN.md`'s `Decisions document:` line. Exit `3` means a person has to add it: leave the
  file alone, record it as a loose end, and carry on.
- [ ] **Run the cold-reader check.** Dispatch a fresh subagent with only the
  repository, told never to open `.plan/`, and ask it at least: *how do I
  test this*, *where is \<a part the plan built\>*, and *why \<a decision the
  triage kept\>*. Name real parts and decisions from this plan. Every
  question it answers wrongly or cannot answer is a gap in the README or the
  decisions record: fix it in this stage, then ask again until it answers.
  Record the questions, its first answers and what was fixed in the ledger
  notes.

<!-- Checkboxes are the resume mechanism: a session that stops mid-stage marks
the row `doing`, ticks the boxes it finished, and writes a handoff note in the
ledger. Re-running the stage resumes from the first unticked box. -->

## Acceptance

- Every loose end captured from the ledger has exactly one outcome: a
  `.plan/PARKED.md` entry (a dated follow-up carrying its date, exact check,
  pass condition and action on failure), an accepted-won't-fix reason, or a
  fix recorded in the `#### Fixes` list (never more than 3) — paste the
  resulting list into the ledger notes as evidence. No issue was filed.
- Under `run: to-end`: every finding in `.plan/findings.md` has an
  `Outcome:` line, and the `fix-round`, `fix-check` and `second-review`
  output is pasted into the ledger notes.
- A pass that added a fix wrote no decisions entry, README change, pointer
  line or proposed issue set. On a clean pass, the rest of this list holds:
- `.plan/PARKED.md` › `## Proposed issue set` was rewritten by this pass.
- Every frozen decision has an outcome in the `#### Kept decisions` list in the
  ledger notes, with how the list was approved, and every entry or ADR on it
  exists at its target path.
- The README describes what the plan built, and the pointer line is present
  whenever a decisions document exists, or is a recorded loose end because the
  script said a person has to add it.
- The cold-reader check's questions, answers and fixes are in the ledger
  notes, and its last pass had no misses.

## Artifacts

<Any `Fix: …` stage (index row, ledger row and stage file) this review added,
none expected; `.plan/PARKED.md` (its entries and the proposed issue set);
the decisions record it wrote (`DECISIONS.md` or the adopted document, and any
ADRs); the README or module doc it updated; the agent instructions file that
gained the pointer line, in words and never as a backticked path in a
`run: to-end` plan, where a critical path named here keeps the stage from
starting. No product code — this stage writes documentation only.>
