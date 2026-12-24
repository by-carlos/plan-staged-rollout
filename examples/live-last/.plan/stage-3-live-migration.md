# S3 — Add the region to the live database

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, What this plan needs from you, Operating protocol) and this
> stage's ledger slice.

## Goal

Every order in the shop's live database has a region, so the report works on
real data. This is the plan's only change to a live system.

## Steps

- [ ] Check the administrator login with `psql "service=shop" -c "select 1"`.
- [ ] Take a backup and note its name in the ledger.
- [ ] Say what is about to change and **ask for the user's yes**. The approval
  recorded in planning is not that yes.
- [ ] Run `migrations/add_region.py` with the batch size in D-3.

## Acceptance

- `select count(*) from orders where region is null` on the live database
  returns 0, and the number of orders is not lower than before the run.
- `python3 -m report.weekly` on the live database prints one line per region.

## Artifacts

No repository files: the change is in the shop's live database. The login
stays in the user's own PostgreSQL service file and is never committed.
