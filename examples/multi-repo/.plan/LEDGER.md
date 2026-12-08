# Notify hub — build ledger

Statuses: `todo → doing → done`, plus `blocked` and `skipped`. Every stage's
ledger writes land here, on the home `plan-notify-hub`, including those of a
stage that changes another repository.

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Payload type in the client | todo | — | — | — |
| S1 Webhook sender in the hub | todo | — | — | — |
| SF Plan review | todo | — | — | — |

## Notes

One block per stage; sessions read only the blocks of their `depends` stages.
