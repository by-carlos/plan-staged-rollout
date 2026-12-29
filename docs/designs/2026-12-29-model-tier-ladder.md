# Model tier ladder: start cheap, climb on failure

Written 2026-12-29 from the discussion on #471. A dated snapshot: it is never
updated afterwards. **The ladder is on hold and nothing here is built.** The
decisions in force live in [`DECISIONS.md`](../../DECISIONS.md).

## The idea

Start a stage on a cheaper model than the plan booked. If the stage's checks
fail, run it again on the booked model.

## Why it is on hold

- **The savings sit in the risky stages.** In two finished run-to-end plans the
  driver could start 30 stages. 21 were on Opus, all raised from Sonnet by the
  tier rules, 19 of them for risk.
- **It pays only above about a 50% pass rate.** Sonnet costs half of Opus, and
  a failed cheap attempt is paid on top.
- **The pass rate on risky stages is unknown.** No logged stage was built on a
  lighter model than booked.
- **Checks are a weak signal for when to climb.** In the model comparison,
  builds with serious faults still passed the existing tests.

## What reopens it

In plans a person attends, book some stages raised for a shared contract or a
costly mistake on Sonnet, never one raised for a risk path. A stage passes when
its own checks pass without a person fixing the code and the final review finds
no defect in it.

**At least 15 passes in 20** reopens the ladder. That is the smallest result
out of 20 that puts the true rate above 50% with 95% confidence.

## The design, for that day

It needs a security review before it is built.

| Part | Design |
|---|---|
| Opt-in | `ladder: on` on the plan flags line, only with `run: to-end`. Absent means today's behaviour. |
| Which stages | Those the driver starts, booked above Sonnet, with a `checks` block. Never the final review, closeout or a risk path. |
| Rungs | Sonnet, then the booked model. Same effort. No repeat on the same model: a session already repeats its own checks until they pass. |
| Checks | A fenced `checks` block under Acceptance, one command per line. The driver reads all of them once at the start; a block changed later puts its stage on the booked model. |
| Weak or edited tests | At least one command runs tests the stage did not write. An attempt that changed or deleted an existing test climbs. |
| Running the checks | After the session ends, before the merge, in the stage's worktree, with a clean tree at the pull request's head and no GitHub login. The driver keeps its heartbeat and the `gh` stand-in alive meanwhile. A time limit; a hang is a failure. |
| Preparing a climb | The driver commits leftovers, clears the stage's ticks, evidence and verified mark, removes check output, and drops the attempt's queued posts. |
| The second attempt | Same branch and pull request, started inside the stage's worktree with the clone added. Another repository's stage starts as today. The failing output is passed as a file path, as data. |
| Telling the session its model | `PSR_STAGE_MODEL`, set at launch. It needs its own `printenv` entry on the allow list, and both copies of the weight check must read it. Without that every cheap stage ends blocked. |
| Log | The rung and the reason for a climb go in the driver's `history.jsonl` and the run review. The driver never writes the ledger. |
| Restart mid-climb | Set aside for a person. Named on `--resume`, it runs on the booked model. |

| Ending of a cheap attempt | Action |
|---|---|
| Checks pass, pull request green, no critical match | Merge, as today |
| A check fails, a pull request check is red, no pull request, or a dead or idle session | Climb |
| GitHub outage, merge conflict or refused merge | As today: a stronger model cannot fix it |
| Critical match, recorded block, or usage limit | As today |

## Other options considered

- **Replay finished stages on Sonnet and have Opus compare them.** Twenty are
  needed to decide, and the finished answer has to be hidden from the builder.
- **A ladder for stages that are not risky only.** 2 of 30 stages would have
  qualified.
- **Run the fix round and second review as driver sessions.** One session
  becomes four, each re-reading the plan.
- **Plugin agents with a pinned model.** Cloud runs and runs without the plugin
  lack them, and no wrong model pick is on record.
