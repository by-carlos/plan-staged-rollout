# Estimates, actuals and the usage report

A plan carries a rough time estimate for every stage, records what each stage
really took, and reports the two side by side at closeout. This file is the
method: how the first estimates are made, how they are measured, and how later
plans learn from earlier ones.

**These are guesses, not promises.** An estimate covers the stage's own work
in a session. It leaves out waiting on the user, blockers and unknowns, so a
stage that stops at a gate will run over it.

## The estimate

- **Where it lives.** The stage index's `estimate` column, one cell per stage,
  and nowhere else (stage files never restate it, like every other column).
- **Its form.** A range in hours: `1–2h`, `0.5-1h` (en dash or hyphen), or a
  bare `2h` when there is no spread. `—` means "not estimated" and is reported
  as such, never counted as zero silently.
- **The plan total.** The `Plan estimate:` line under the plan flags, computed,
  never added up by hand (in every command on this page, call `python` where
  that is the interpreter's name, Windows):

  ```
  python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/estimates.py" plan --plan-dir .plan
  ```

  It prints two totals. **Summed** is every stage end to end, the session time
  the plan costs. **Elapsed** is the longest `depends` chain, the clock time
  when every wave runs in parallel; it is the floor no amount of parallelism
  removes. With a ledger beside it, the same command prints `remaining_line`:
  what is left once `done` and `skipped` stages drop out.
- **The scale.** The `Estimate scale:` line under the plan estimate: the one
  number every range in the index was multiplied by, `1` when none was. It is
  the `scale_line` that `calibrate` prints (see *Calibration*). A stage added
  or re-estimated later uses this recorded scale, never a fresh one, so one
  number stays true for the whole plan.

## The first rule: judged, anchored

Before any actuals exist, the planner judges each stage's range from its
Steps and Artifacts, against these anchors. They come from the measured times
of 88 finished stages in one maintainer's effort log (November and December
2026), so another setup may differ; *Calibration* corrects for that.

| A stage that… | Range |
|---|---|
| edits one or two documents, no code | `0.1–0.25h` |
| changes one script or module, with its tests | `0.2–0.5h` |
| adds a component across several files, with tests | `0.25–0.5h` |
| builds a keystone others depend on, or crosses repos | `0.3–0.5h` |
| reviews the plan (`SF`) | `0.2–0.4h` |

Widen the range rather than raise its middle when a stage is uncertain, and
split a stage whose honest range runs past 1h (8 of the 88 measured stages did).
The rows sit close together because the measured times do: a bigger stage took
only a little longer than a small one. The `model` and `effort`
columns do not set the estimate: effort is reasoning depth, not amount of
work.

One caveat, from early evidence (December 2026, rebuilds of a few single
tickets, several running at once): Sonnet at `xhigh` took about 1.2 times as long as Sonnet
`high`, 1.5 times as long as Opus `high` and a little over twice as long as
Opus `medium`. Ranges learned from stages built on Opus are therefore likely
too short for stages moved to Sonnet `xhigh`. No multiplier is added for it:
*Calibration* corrects for it once actuals exist.

## Actuals

Each session that works on a stage, whether it finishes, stops `doing` or
stops `blocked`, adds one line to the stage's notes block in `LEDGER.md`:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/effortlog.py" usage
```

It prints JSON whose `line` is pasted as is:

```
Actuals: 2026-07-08T12:41:09Z → 2026-07-08T15:02:44Z · 142 min · tokens in=212 out=48310 cache_read=6120455 cache_write=301877 · subagents=1
```

- **Source.** The session's own transcript (`<session-id>.jsonl`), the only
  record present in the CLI, the desktop app and cloud sessions alike. Each
  streamed message is counted once; subagents' transcripts are included.
- **Time** is wall clock from the transcript's first entry to its last, so it
  includes time spent waiting on the user.
- **Tokens only.** No dollar cost and no share of a usage limit: cost needs a
  price table that goes stale and means nothing on a subscription, and a
  usage limit is the account's, shared with every other session.
- The fields are raw integers on purpose: `estimates.py report` reads them
  back. A resumed stage has one line per session, and the report sums them.
- **A stage is not recorded `done` without one.** The finish protocol runs
  `estimates.py check --plan-dir .plan --stage <ID>` first; it exits 1, naming
  the stage, when the notes block has no `Actuals:` line. Where `usage` itself
  cannot run (it exits 2: no session id, no transcript, or no usage yet), write
  `Actuals waived: <reason>` in the block instead. The check accepts it; the
  report still lists the stage as not measured.

## The usage report

`/plan-close` prints it and puts it in the final PR body, before `.plan/` is
removed:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/estimates.py" report --plan-dir .plan
```

Per stage: status, estimate, actual hours, tokens in (cache included), tokens
out and the number of measured sessions. Then the plan's estimate, its
actual summed and elapsed hours, its token totals, and every stage with no
`Actuals:` line, named rather than guessed.

### Runner-measured stages

A stage session that crashes or times out ends before it writes its
`Actuals:` line. When the local runner (`/plan-run-local`) started it, the
report can still fill the gap:

- **Where from.** The runner appends one line per ended stage session to
  `history.jsonl`, beside its status file in the clone's git directory
  (`plan-run-local/<plan slug>/`). Unlike the status file, a new run never
  resets it. The report finds it from the branch the clone is on, so run it
  on the plan branch in the clone the runner ran in, or pass
  `--runner-history <path>`.
- **Which stages.** Only a stage with no `Actuals:` line and no
  `Actuals waived:` line. A measured stage is never topped up, and a waived
  stage stays waived: it was waived because its transcript could not be read,
  so the same lookup would usually fail again.
- **How.** For each session the runner recorded for the stage, the session's
  own transcript first, measured exactly as `effortlog.py usage --session <id>`
  measures it. When no transcript is found, the runner's start and finish
  times and the token counts from the session's final result, blank when it
  never got that far. A session that started before this plan's `PLAN.md`
  was committed belongs to an older plan under the same slug and is skipped.
- **Marking.** The row's Sessions cell reads `<n> runner`, and a
  **Runner-measured** line names each such stage and where its figures came
  from. **Not measured** lists only the stages still blank.
- **Reach.** Local-runner runs only, closed out from the same clone while the
  transcripts are still on disk. Attended `/stage-run` sessions and cloud runs
  leave no runner history. Calibration reads the effort log, not the ledger,
  so it does not change.

## Calibration

The ledger is deleted at closeout, so what later plans learn from is the
effort log (`CLAUDE_EFFORT_LOG`, opt-in). Each `/stage-run` row carries the
stage's `estimate`, the plan's `estimate_scale`, its measured
`elapsed_minutes` and its `tokens`.
`/plan-stages` runs, before estimating:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/estimates.py" calibrate
```

- It groups the `stage-run` rows that carry both an estimate and a measured
  span by stage, sums each stage's sessions (a resumed stage logs one row per
  session), and keeps only stages that reached `stage-done`. It divides each
  estimate's midpoint by its `estimate_scale`, which gives back the range as
  judged from the anchors, divides the actual hours by that, and reports the
  **median** ratio as `factor`.
- **Why the scale is undone.** The factor is applied to the anchors, so it has
  to be measured against them. Measured against ranges that were already
  scaled, each plan's factor corrects the previous plan's factor instead, and
  the estimates swing without settling.
- A stage logged without a scale is set aside and counted in `unscaled`: what
  its range was before scaling cannot be known.
- With fewer than three usable stages, or no log, `factor` is null: use the
  anchors as written.
- Otherwise judge the range from the anchors as before, then multiply both
  ends of **every** stage's range by `factor`, with no exceptions, and say so
  in the bootstrap's announcement ("estimates scaled by 1.4 from 12 past
  stages").
- Either way, write `scale_line` under the plan estimate as printed.
- **Replacing the anchors again** breaks the link to every scale logged so
  far, since each one refers to the anchors of its day. The pull request that
  does it must also make `calibrate` set those older rows aside.

A token estimate is not made yet. The log now records tokens per stage, and
one is added the same way once there are enough rows to base it on.
