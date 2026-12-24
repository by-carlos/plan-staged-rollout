# S1 — Report by region

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, What this plan needs from you, Operating protocol) and this
> stage's ledger slice.

## Goal

The weekly report groups sales by region, in the order D-4 gives.

Works against: `shop_test`, the throwaway database S0 creates, after its migration script has run on it

## Steps

- [ ] Group the totals by region in `report/weekly.py`.
- [ ] Test the totals in `tests/test_weekly.py`, an empty week included.

## Acceptance

- `python3 -m unittest tests.test_weekly` passes against `shop_test`.

## Artifacts

`report/weekly.py`, `tests/test_weekly.py`. No secrets involved.
