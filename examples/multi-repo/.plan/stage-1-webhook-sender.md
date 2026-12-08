# S1 — Webhook sender in the hub

> First read `.plan/PLAN.md` (Frozen decisions + Operating protocol) and
> `.plan/LEDGER.md`. This stage changes the home repository.

## Goal

The hub posts a `FailurePayload` to the configured webhook URL when a check
fails.

## Steps

- [ ] Add `hub/webhook.py` using the client's `FailurePayload`.
- [ ] Test it against a stub server in `tests/test_webhook.py`.

## Acceptance

- `python -m pytest tests/test_webhook.py -q` passes.

## Artifacts

`hub/webhook.py`, `tests/test_webhook.py`. The webhook URL comes from the
environment; no secret is committed.
