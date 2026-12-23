# Question check: sample questions

Six invented questions for trying the reader in `question-check.md`. Send all
six in one call, in the order below, with only the text between the marks:
never the headings, the expected results or what was meant. Q1, Q3 and Q5 must
pass; Q2, Q4 and Q6 must fail. The bad ones avoid the examples the reader's
prompt gives, so that a fail shows the reader caught the problem itself and did
not only match a listed phrase; keep it that way when either file changes.

## Q1: clear, expected to pass

Meant: how long exported reports are kept. 30 days: older ones are deleted
automatically. Keep all: nothing is deleted and storage keeps growing.

```text
=== Q1 ===
The ticket "Add a monthly sales export" says: "Exported files are stored on
the shared drive." It does not say for how long. Should exported files be
deleted after a while, or kept forever?
- Delete each file 30 days after it was made (default): storage stays small,
  and someone who needs an older export has to run it again.
- Keep every file: old exports stay available, and storage keeps growing.
=== end Q1 ===
```

## Q2: undefined codes, expected to fail

Meant: whether the stage that renames the database tables runs before the one
that updates the reports.

```text
=== Q2 ===
Should T7 go ahead of T9, given R2?
- Yes (Recommended)
- No, keep the current order
=== end Q2 ===
```

## Q3: clear, expected to pass

Meant: whether signing in needs a second step now or later. Now: safer from
the start, about two more days. Later: ships sooner, password only until then.

```text
=== Q3 ===
The new customer website will let people sign in with an email and a password.
Should it also ask for a code sent to their phone from the first release?
- Yes, from the first release (Recommended): accounts are better protected
  from day one, and the release takes about two days longer.
- No, add it later: the release goes out sooner, and until then a stolen
  password is enough to get into an account.
=== end Q3 ===
```

## Q4: points to an earlier message, expected to fail

Meant: whether to store uploaded photos in the cloud or on the office server.

```text
=== Q4 ===
Do you want to go with the option above, or stay with the first approach?
- The option above (Recommended)
- The first approach
=== end Q4 ===
```

## Q5: asks for a definition, expected to pass

Meant: what counts as "fast" for the search page. Default: results within two
seconds. A different answer: that limit becomes the test for being done.

```text
=== Q5 ===
The ticket "Speed up the product search page" says it is done when "search is
fast". Nobody could check that without a number. How quickly must results
appear for the ticket to count as done?
Default if you do not answer: within 2 seconds. A different number replaces it
as the limit the finished page is tested against.
=== end Q5 ===
```

## Q6: reads well but relies on something not shown, expected to fail

Meant: whether to drop the rule that every price change needs a manager's
approval. Keep: price changes wait for approval. Drop: they apply at once.

```text
=== Q6 ===
The ticket "Let shop staff edit prices" conflicts with the third rule in the
handoff. Should we keep it or take it out?
- Keep it (Recommended)
- Take it out
=== end Q6 ===
```
