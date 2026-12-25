# Handing off the next stage: cards, chips and the whole run

What an attended session adds to the printed stage commands when it ends.
`/stage-run` step 7 reads this file at that point and not before, so a stage
does not carry it while it works; `/plan-stages` and `/plan-run-local` follow
the same rules. A run launched with `--unattended` needs none of it.

- **Desktop-app chips (in addition to the printed commands).** When the
  `spawn_task` tool is available (it exists only in the Claude desktop
  app), this is not a cloud session (`CLAUDE_CODE_REMOTE` is not `true`),
  and the run is not `--unattended`, also call `spawn_task` once per stage
  in the runnable set, so the operator can start it with one click:
  - `title`: "Run stage \<N> of plan-\<slug>".
  - `prompt`: when `.plan/RUNNER.md` exists, the one-line runner
    instruction **"Run stage S\<N> of plan branch plan-\<slug>. The plan
    lives only on that branch, so first run `git fetch origin
    plan-<slug> && git checkout -B plan-<slug> origin/plan-<slug>`,
    then follow `.plan/RUNNER.md`."** — it works in every launch mode,
    cloud included, where the plugin is not installed. The checkout must
    be in the prompt: **Send to cloud** starts a clone on the default
    branch, where `RUNNER.md` does not exist yet (see
    `remote-driver.md`, *Firing one stage*). Only a plan without `RUNNER.md`
    gets `/plan-staged-rollout:stage-run <N>`, which a cloud session
    cannot run.
  - `cwd`: the clone's root.
  - `tldr`: the stage's name, its recommended model, effort and `gate`,
    and "Choose **Start locally**."

  **When `spawn_task` is not available but `start_session` is** (some
  desktop-app sessions carry one and not the other; the tool is listed as
  `mcp__ccd_session__start_session`), use `start_session` instead — under
  the same conditions (not a cloud session, not `--unattended`), the same
  once-per-stage rule, the same `title` and `prompt` text, with:
  - `initiation`: `"own_initiative"` — the operator did not ask for this
    stage to be started, so it waits as a card until they click it or say
    "start it"; on "start it", call `start_session` again with only the
    card's `proposal_id`.
  - `background`: required, at least 80 characters — the plan slug, the
    stage, what the finished stage left behind, and that the new session
    must follow the fresh-session rule at the top of `stage-run.md`.
  - `use_worktree`: `false` — the stage creates its own worktree at
    protocol step 4, so the app must not make one.
  - `cwd`: the clone's root, only when this session is not already in it.
  - `target`: `"local"`; never `"cloud"` (that is `/plan-run-cloud`'s job).
  - `model` / `effort`: pass the stage's recommendation only when it is at
    or below this session's own (the tool ignores anything higher); omit
    otherwise and the session inherits, then stops at the model check.
  - Never `wake_when_done` (refused with `own_initiative`) and never
    `permission_mode`.

  When neither tool exists (and the run is attended and not a cloud
  session), print the command and say in one line that this session has no
  chip tool — do not skip the step silently or substitute another surface.

  For a `start_session` card, tell the operator instead: *"Click the card
  for the stage to start it here, or tell me to start it. It starts on
  \<model> / \<effort> unless the stage asks for lighter ones; if the stage
  needs heavier ones it stops and offers to switch for you (or, without
  that option, tells you what to switch to, then you type **go**)."*

  For a `spawn_task` chip, tell the operator how to use it, in one plain
  paragraph: *"In the
  desktop app, click the chip for the stage (top right of the window) and
  choose **Start locally** — Send to cloud may use additional credits.
  The new session starts on this session's model and effort (\<model> /
  \<effort>); if the stage needs different ones it stops and offers to
  switch for you, or tells you what to switch to and you type **go**. On a phone (Remote Control) or
  in a terminal there is no chip — paste the command above into a fresh
  session instead."* The other two launch modes are covered in
  `docs/staged-rollout.md`, not repeated here: **Start with worktree**
  works but leaves an unused app worktree based on the default branch,
  and **Fix in this session** is refused (the fresh-session rule at the top
  of `stage-run.md`).

  The printed command stays exactly as it is: the chip is an addition,
  never a replacement, because nothing outside the desktop app sees it.

- **The whole run, in a `run: to-end` plan.** When the plan flags line
  carries `run: to-end` and the runnable set is not empty, also offer the
  whole run, not only the next stage: print
  **`/plan-staged-rollout:plan-run-local`** next to the stage commands,
  saying in one line that it runs every remaining stage on this machine,
  each as its own fresh session and past blockers, to one review and one
  merge ask per repository. Where the chip step above makes a card, make
  one more with the same tool, conditions and fields except `title` "Run
  plan-\<slug> to the end", `prompt` `/plan-staged-rollout:plan-run-local`,
  and the `model`/`effort` from `commands/plan-run-local.md`'s *Launch
  hint* in place of a stage's; it sits next to the next-stage chips. Under
  `--unattended` there is nothing to add: the session was launched by a
  runner, which goes on by itself. A plan with no `run` entry, or
  `run: watch`, gets no whole-run offer here: its announcement stays
  exactly as above.

  **In the VS Code extension there is no card, but there is a button.** When
  the `mcp__plan-staged-rollout__offer_whole_run` tool is listed (the plugin
  registers it only there), this is not a cloud session and the run is not
  `--unattended`, also call it with `plan` set to the slug. It puts a **Run
  to the end** button above the prompt box, which runs the command in this
  session, on its current model and effort. Say so in one line, and that
  pasting the printed command into a new conversation starts it fresh
  instead. When the tool is not listed, say
  nothing about it.
