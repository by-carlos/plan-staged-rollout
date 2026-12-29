# Order region — staged rollout plan

Plan slug: `order-region`

A small example of a plan that needs an install, a login and one change to a
live system. A shop's weekly sales report cannot group orders by region,
because the orders table does not hold one.

## Requirements

- **Outcome:** the weekly report shows sales per region, past orders included.
- **Constraints, ranked:** (1) the shop keeps taking orders during the change;
  (2) no order is lost or changed apart from its new region.
- **Out of scope:** other reports; moving the database.
- **Done, as checks:** `python3 -m unittest` passes; on the live database, no
  order has an empty region.

## Frozen decisions

- **D-1 — The region comes from the delivery address, not the billing one**
  *(Needs you — answered)*. The report is about where goods go. Rejected:
  billing address, which is often a head office.
- **D-2 — Region names are stored as text, not as a new table** *(Decided)*.
  There are five and they do not change; a table is easy to add later.
- **D-3 — Past orders are filled in 1,000 at a time** *(Default for now — S0
  settles it)*. S0 times three sizes on the test copy and picks the largest
  that holds no lock longer than a second. The live change (S3) uses it.
- **D-4 — The report lists regions from the highest sales down** *(Default
  for now — revisit after the first month)*. Only the report stage (S1) uses
  it.

## What this plan needs from you

Everything a person must provide, collected once the stages were final and
asked in one message. An open item blocks only the stages it names.

| Item | Kind | Stages | State |
|---|---|---|---|
| Which address gives an order its region (D-1) | decision | S0, S1 | settled |
| PostgreSQL, server and client, on this machine | install | S0, S1, S3 | settled |
| The shop database's administrator login, at the hosting provider | login | S3 | open — blocks S3 |
| Adding the region to every order in the shop's live database | live approval | S3 | agreed |

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |
|---|---|---|---|---|---|---|---|---|---|
| S0 Migration script | `stage-0-migration.md` | — | direct | inline | opus | medium | auto | 0.4–0.8h | |
| S1 Report by region | `stage-1-report.md` | S0 | direct | inline | sonnet | medium | auto | 0.3–0.6h | |
| S2 Carry decisions out of `.plan/` | `stage-2-carry-decisions.md` | S0, S1 | direct | inline | sonnet | medium | auto | 0.1–0.2h | |
| S3 Add the region to the live database | `stage-3-live-migration.md` | S0, S1, S2 | direct | inline | opus | medium | live | 0.3–0.5h | |
| SF Plan review | `stage-f-review.md` | S2, S3 | direct | inline | opus | high | auto | 0.2–0.4h | |

Plan flags: `run: watch` · `merge: auto` · `plan-dir: delete` · `final-merge: merge`

Tier raised: S0 sonnet medium → opus medium — model guide trigger 5:
`migrations/` in its `## Artifacts`; S3 sonnet medium → opus medium — trigger
4: it changes the live database.

Plan estimate: summed 1.3–2.5h · elapsed 1.3–2.5h

Estimate scale: 1
