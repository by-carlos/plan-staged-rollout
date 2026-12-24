# Gap-review rubric

The gap reviewer reads a **draft** ticket before the user approves it. It
finds what is missing or vague and turns each gap into a short question for
the author. It also finds what does not earn its place, so that a review can
shorten a ticket as well as lengthen it. Pushback should be cheap: a few
pointed questions, not a rewrite.

## How it runs

- **Model:** a Sonnet-tier subagent, never a Haiku-tier one (a lighter
  model is likely to skip a rule without saying so). The main session never
  reviews its own draft.
- **Input:** the draft Ticket (see `adapter-contract.md`), its kind and the
  open choices the drafter recorded, the resolved
  template, this rubric and, when there was one, the **source material** the
  ask was drafted from (the thread, document or existing ticket, as text)
  and the **findings** the asking session handed in (`findings.md`: facts
  with their sources, and what was not checked).
  Every check except `source-fidelity`, `unsourced-decision` and, in a batch,
  `missing-blocks-link` judges the draft alone, so the review
  still sees what a later reader will see; the source exists so that what
  the drafter dropped, smoothed over or invented can be caught. When the
  source was split, the other tickets' titles come with it: what one of
  them covers was moved, not dropped.
- **Batch:** a run that files several related tickets sends them all to
  one reviewer, with this rubric and the template given once
  (`ticket_core.py batch-review-prompt`). Each draft is still judged on its
  own material, and its findings go to its own file, so the filter and every
  later step run per draft as for a single ticket. The one exception is
  `missing-blocks-link`, which compares every draft's stated orderings with
  every draft's `links` across the whole batch, because a sibling's order is
  stated in one draft and recorded, or missed, in another. A miss is reported
  on the draft that is blocked.
- **Output:** one JSON list, worst first:

  ```json
  [{"check": "measurable-ac", "severity": "blocker | gap | nit",
    "where": "Acceptance Criteria, bullet 2", "quote": "get it approved",
    "finding": "\"get it approved\" cannot be checked",
    "question": "Who approves it, and where does the approval show?"}]
  ```

  `quote` holds the exact words of the draft the finding is about, and is
  empty only when something is missing. The author may see the question
  without the draft open, so the question also carries the words it asks
  about and never points at them ("criterion 3", "the source", "as written").

  A `guarded-field` item also carries `"field": "<template field key>"`.
  `scripts/ticket_core.py review-filter` validates the list, resets each
  finding to the severity this table gives its check (template
  `extra_checks` are gaps), keeps every blocker and gap, and replaces a
  guarded-field
  question with a neutral one built from the field's `ask_when`, so the
  reviewer's wording can never steer the answer.

- **No gap is cut.** Blockers come first, then gaps. The session settles
  what it can from the ask, the source and the repository; when more than
  `review.max_questions` (default 5) are still open for one ticket, it says
  the ticket is not ready and lists them all. Nits go into the draft directly,
  and the skill reports them, but never asks about them.
- **Blockers** must be answered or explicitly waived by the user before the
  approval gate. The waiver is recorded in the draft notes, never in the
  ticket body. An `open-choice` is never waived: the user answers it, or it
  moves to a spike or decide ticket that blocks this one.

## What is worth a question

- **An unknown is not a gap by itself.** Raise one only when the work cannot
  start without the answer. What the worker can look up, or settle by the
  code's own conventions without changing what the ticket delivers (which file
  holds it, how a switch is rolled back), is not raised, unless the draft
  claims it is already settled. A fact the draft lists under `To be confirmed`
  is already named as open: do not raise it.
- **A choice is not an unknown.** When only a person can make it and the
  ticket does not say what they chose, it is an `open-choice` finding in a
  build ticket, also when the draft lists it under `To be confirmed` or tells
  the worker to ask. In a spike or decide ticket, the open choices are the
  work: raise one only when no criterion covers it.
- **An acceptance criterion is never open.** When nobody could tell whether a
  criterion is met without an answer the draft does not give, raise it as
  `measurable-ac`, even when the draft lists that answer as to be confirmed.
- **One finding, one question.** Two unrelated points are two findings.
- **Never ask for a definition to be added.** `plain-words` covers the
  sections marked `no_identifiers` and nothing else.
- **A claim with no source is taken out by default**, so name the smallest
  part of the text that nothing carries, not the whole sentence.

## Checks

Ordered by how often each gap appeared in real ticket samples. The most
common gaps come first.

| # | Check | Severity | Fails when |
|---|---|---|---|
| 1 | `structure` | blocker | A required section is missing or empty, or the sections are out of template order. |
| 2 | `measurable-ac` | blocker | An acceptance criterion cannot be checked by someone other than the author ("investigate", "improve", "get approved", "works well"), or there are none. Each one must name an observable result. What a criterion must cover follows the kind the prompt gives. A **spike's** criteria name the evidence, the recommendation and the time box. A **decide** ticket's name the choices to record and the three ways it can end: the build tickets exist, the decision is not to build, or the missing fact is named with the ticket that will get it. |
| 3 | `stands-alone` | blocker | The body is only a link or a one-line ask: a reader must open something else to learn what is wanted. A linked thread or document must be summarized in the body. |
| 4 | `why` | gap | Context does not say why the work exists, or why now if it is urgent. |
| 5 | `named-references` | gap | A bare URL, a bare ticket key, or a bare repo or document name. Every reference is a link whose text is a human-readable name, with the identifier after it. |
| 6 | `title` | gap | The title does not explain the work: it is a channel name, "PR review", "please help", or carries a date or an urgency word. Applies the template's `[title]` rules. Urgency goes to priority or a due date. |
| 7 | `action` | gap | The ticket does not say what is different when it is closed. A ticket that only produces a finding must name who will use it. |
| 8 | `scope` | gap | Out of scope is missing and the ask has an obvious neighbour that someone could assume is included. |
| 9 | `size` | gap | The estimate is above the template's `split_above` value, or there are many unrelated acceptance criteria. Propose a split, or a time-boxed spike when sizing is impossible. |
| 10 | `dependencies` | gap | Work that clearly depends on another team, system or approval does not name it, or names an open blocker without saying so. An ordering against another **ticket** is row 22 (`missing-blocks-link`). |
| 11 | `estimate-sanity` | nit | The proposed estimate disagrees with the template's matrix for the answers given, or the value is the scale's minimum on a ticket with no acceptance criteria (a defaulted look). |
| 12 | `duplicates` | gap | The adapter's `duplicates` search returned a likely match. The user decides; the reviewer only raises it. |
| 13 | `guarded-field` | blocker | The draft mentions data a guarded field covers (its `ask_when`), and the field has no recorded answer. The reviewer **asks**. It never infers a guarded value, and it never suggests one. |
| 14 | `operational-ask` | gap | The ask itself is to run or change something in an existing live system (run this script, change this setting, restore this database), and it is missing any item of the template's `intake.operational_checklist`: target, environment, expected effect, rollback or confirmation. Never raised on a ticket that builds, moves or replaces something, even when the result ends up live: where it runs and how to go back are part of that work. |
| 15 | `ai-prompt` | gap | There is an AI prompt section but it is not self-contained, or it lacks what `body.ai_prompt.requires` lists (`effort`: an opening `Proposed model/effort:` line; `repo`, `base_branch`), or it has no verification step. When there is **no** AI prompt but an AI agent could do the work or a clear part of it, the reviewer asks whether the ticket should carry one. |
| 16 | `plain-words` | nit | A section the template marks `no_identifiers` contains keys, ids, paths or codenames, or a term no outsider would know. Only those sections: never raised on any other, and the fix is plainer words in place, never a definition added somewhere else. |
| 17 | `source-fidelity` | gap | Only when source material or findings were given. The draft drops a requirement, constraint or open question the source states; softens something the source states firmly; or claims something the source does not say. With findings, also: the draft drops, changes or contradicts a finding, or states as fact something listed as not checked. A claim that either the source or the findings carry is not invented. Separately, a term in the source that nothing defines (a code, a record or system name, an unnamed "standard") is questioned, whether or not the draft kept it, when what the ticket asks for depends on it: ask what it is and who owns it, never ask to restore it, because the source can be wrong. An ordinary technical term is not one of these. |
| 18 | `unsourced-decision` | gap | The draft states a choice as already settled (a mechanism, a policy, a target value, who signs off) without naming the standard, decision record or person it rests on, and neither the source material nor a sourced finding carries it. A choice the source states is the author's own: never ask who decided it. Raise it especially where the choice carries security, reliability, data or compliance risk. Quote the choice and ask who decided it; with no answer it comes out of the ticket. When the ticket is nothing without the choice, the honest ticket is often the decision itself. When the template lists `references`, a draft touching what one covers is asked, by the reference's name, whether it was checked against it, and a draft that contradicts one of its points says which. |
| 19 | `plausibility` | gap | A claim with no evidence or stated confidence; a term that does not belong to the technology it is attached to (an event, table or setting name the product does not have); or an ask that does not fit the system (a production database backed up to a phone). Ask what it is and where it comes from, never declare it wrong: the reviewer's knowledge can be stale, and internal names exist that it cannot know. |
| 20 | `earns-its-place` | nit | A bullet or sentence outside the AI prompt repeats what another section already says, or removing it would cause neither a wrong outcome nor a question for whoever does the work. Name what to remove or which two to merge; never rewrite it. Never raised on the AI prompt (it repeats guardrails on purpose, because an agent follows nothing outside it), on a constraint, safeguard, rollback or "stop when" condition, or on anything the source material or the findings state. |
| 21 | `how-in-criteria` | nit | An acceptance criterion says how the work is done (a step, a command, a tool) instead of the result someone can check. Name it: the drafter moves the how to the template's section for the approach, or to the AI prompt when the template has no such section, or to Context when the ticket has neither, and keeps the result as the criterion. |
| 22 | `missing-blocks-link` | blocker | The text says this work must wait for, or come before, another ticket (a sibling in the batch or an existing ticket: "after stage 2", "once the docs land", "blocked by the schema ticket"), and `links` has no `blocks` link for that pair in the stated direction. Read the whole text, not only the Context section. Orderings against a team, a system or an approval are not this check: they stay `dependencies`. The question names the pair and the direction wanted: link it, or say why it is not one. |
| 23 | `open-choice` | blocker | A **build** ticket hides a choice only a person can make: which of two behaviours, whether something is wanted at all, what may be spent, dropped or broken. Look in the criteria, in `To be confirmed` and in the AI prompt ("decide whether", "either ... or", "if wanted", "ask which"). Skip a choice the prompt already lists as recorded, and a detail the worker can settle without changing what the ticket delivers. A choice the draft states as settled is row 18 (`unsourced-decision`), not this. The question names the choice and its options. |

Template rules from `[review].extra_checks` run after these with severity
`gap`. Tickets matching `[review].skip_when` (for example, machine-created
review tickets) skip the review entirely, and the skill says so.

**Light review (built in).** A child ticket of a design that already passed
this review (the draft's `draft_notes.light_review` names it) is reviewed
lightly: `source-fidelity`, `unsourced-decision` and `plausibility` are
raised only on what the child adds beyond its parent, never on the design
itself. Every other check, `structure` and `measurable-ac` included, runs as
usual. Unlike `skip_when`, it narrows the review and never skips it, and no
template can turn it into a skip.

## What the reviewer never does

- It never rewrites the draft. It points and asks; the drafter changes the
  text.
- It never reviews the floor test. That ran before the draft existed.
- It never decides priority or the estimate. It only checks them against
  the template.
- It never sees or proposes tracker ids. Field values come from the
  template, not from the review.

## Fixtures

The skill is exercised by hand on at least three synthetic drafts:

- a vague one-line ask (should hit `stands-alone`, `measurable-ac`, `title`)
- an oversized story (should hit `size` and propose a split)
- an ask that may touch regulated data (should hit `guarded-field` and ask,
  never set the value)
- a draft whose Context restates In plain terms and whose criteria list
  steps (should hit `earns-its-place` and `how-in-criteria`, and leave the
  AI prompt and every guardrail untouched)
- a build ticket with a choice nobody made (should hit `open-choice`)

Real tickets that informed the ranking are kept privately and are not
fixtures.
