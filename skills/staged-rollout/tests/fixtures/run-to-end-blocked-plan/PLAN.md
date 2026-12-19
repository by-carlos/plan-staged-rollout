# Run to the end — plan

A fixture for `test_run_continue.py`: one stage that blocks (S0), the stages
that depend on it directly (S1) and through another (S3), and an independent
chain (S2, then S4) that a run to the end carries on with.

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate |
|---|---|---|---|---|---|---|---|
| S0 Blocker | `stage-0-blocker.md` | — | direct | inline | sonnet | low | auto |
| S1 Dependent | `stage-1-dependent.md` | S0 | direct | inline | sonnet | low | auto |
| S2 Independent | `stage-2-independent.md` | — | direct | inline | sonnet | low | auto |
| S3 After dependent | `stage-3-after-dependent.md` | S1 | direct | inline | sonnet | low | auto |
| S4 After independent | `stage-4-after-independent.md` | S2 | direct | inline | sonnet | low | auto |

Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete`
