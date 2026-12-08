# S0 — Payload type in the client

> First read `.plan/PLAN.md` (Frozen decisions + Operating protocol) and
> `.plan/LEDGER.md`. This stage changes `notify-client` (its `repo` cell);
> its worktree comes from the sibling clone `../notify-client`.

## Goal

A `FailurePayload` type in the client library matching the frozen payload
shape, so the hub can import it.

## Steps

- [ ] Add `notify_client/payload.py` with `FailurePayload` and `to_json()`.
- [ ] Test round-tripping in `tests/test_payload.py`.

## Acceptance

- `python -m pytest tests/test_payload.py -q` passes in `notify-client`.

## Artifacts

`notify_client/payload.py`, `tests/test_payload.py` (in `notify-client`). No
secrets involved.
