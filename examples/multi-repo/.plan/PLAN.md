# Notify hub — staged rollout plan

Plan slug: `notify-hub` · home repository: this one (`notify-hub`)

A small multi-repository example (issue #382): the plan lives here, in the
home repository, and one stage changes another repository, `notify-client`,
whose clone sits beside the home clone as `../notify-client`. The progress
record (`LEDGER.md`) stays at home for every stage.

## Requirements

- **Outcome:** the hub sends a webhook when a check fails, and the client
  library exposes the payload type the hub sends.
- **Done, as checks:** `python -m pytest -q` passes in both repositories.

## Frozen decisions

- **Payload shape** *(Decided)*: `{"check": str, "status": "fail", "at": iso8601}`.
- **Branching:** `main` → `plan-notify-hub` in each repository; stage
  branches `plan-notify-hub-s<N>` are cut from the plan branch of the
  repository the stage changes; the final PRs go into each `main`, client
  first, home last.

## Repositories

| repo | url | final-merge |
|---|---|---|
| notify-client | https://git.example.invalid/acme/notify-client.git | squash |

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |
|---|---|---|---|---|---|---|---|---|---|
| S0 Payload type in the client | `stage-0-payload-type.md` | — | direct | inline | opus | medium | auto | 0.5–1h | notify-client |
| S1 Webhook sender in the hub | `stage-1-webhook-sender.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h | |
| SF Plan review | `stage-f-review.md` | S1 | direct | inline | opus | medium | auto | 0.5–1h | |

Plan flags: `merge: manual` · `plan-dir: delete` · `final-merge: merge`

Plan estimate: summed 2–4h · elapsed 2–4h

Tier raised: S0 sonnet medium → opus medium — model guide trigger 3: the
payload type the hub imports.
