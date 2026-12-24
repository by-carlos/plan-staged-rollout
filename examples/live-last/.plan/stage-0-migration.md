# S0 — Migration script

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, What this plan needs from you, Operating protocol) and this
> stage's ledger slice.

## Goal

A script that adds the region to the orders table and fills it in for past
orders, proven on a test copy, so the live change (S3) only has to run it.

Works against: `shop_test`, a throwaway PostgreSQL database on this machine — `createdb shop_test && psql shop_test -f tests/shop_schema.sql` starts it, with 50,000 made-up orders

## Steps

- [ ] Write `migrations/add_region.py`: add the column, then fill past orders
  in batches. Running it twice changes nothing the second time.
- [ ] Settle D-3: time batches of 500, 1,000 and 5,000 on `shop_test`, then
  rewrite the entry in `PLAN.md` as **Decided** with the timings.
- [ ] Test it in `tests/test_add_region.py`, the second run included.

## Acceptance

- `python3 -m unittest tests.test_add_region` passes against `shop_test`.
- `grep -A1 "D-3" .plan/PLAN.md` shows the entry as **Decided**.

## Artifacts

`migrations/add_region.py`, `tests/test_add_region.py`,
`tests/shop_schema.sql`. No secrets involved.
