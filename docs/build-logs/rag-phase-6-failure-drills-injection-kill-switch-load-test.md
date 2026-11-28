# RAG Phase 6: failure drills, injection guard, kill switch, load test and runbook (28 Nov 2026)

Status: the 28 Nov row is done. Evidence: [failure-drills-injection-kill-switch-load-2026-11-28.md](../evidence/failure-drills-injection-kill-switch-load-2026-11-28.md). The work was planned for 28 Nov and finished the same evening. The G6 scorecard (29 Nov) is next.

This is the log for RAG Phase 6. The Phase 4 and 5 log is [rag-phase-4-5-service-and-tracing.md](rag-phase-4-5-service-and-tracing.md). The architecture is on the [v0.17 page](../architecture/v0.17-failure-drills-injection-guard-kill-switch-and-load-test.md) and the runbook is [runbook.md](../runbook.md).

## 28 Nov: failure drills, injection guard, kill switch, load test, runbook

A fault in the model, the database or retrieval now ends in fixed words and a hand-off, under one deadline. Instructions hidden in documents were measured with the guard off, then guard added and measured again. The four tables that hold write actions refuse every write when one database flag is off. A light load test and a runbook close the row. Code commits: `530ef92`, `1ff0475`, `430170c`, `67dd81d`, `7a813a0` (load test), `68b59a4` (guard desk eval), and `71b4de7` for ADR-089 to ADR-097.

| Area | Finding | How we handle it | Check |
| --- | --- | --- | --- |
| Faults | An exception in the model or database reached the service as a 500, and a slow call had no limit. | `safe_desk_answer` wraps the desk: any exception, a bad shape or 60 seconds (`DESK_DEADLINE_S`) gives a refusal with a fixed sentence and a hand-off reason from the kind of exception only. | `test_desk_safe.py` (33), `test_failure_drills.py` (12 of 12). |
| Nothing retrieved | With no sources the old code still asked the model (FD07). | `desk.py` returns a fixed sentence and a hand-off when there are no lines, and does not call the model. | FD07. |
| Code word as reply | A failed verification gave the literal `NOT_FOUND` as the reply (FD09). | A fixed sentence, `UNVERIFIED_REPLY`, points to the Help Centre. | FD09. |
| Error text in replies | An error message can hold a connection string. | Reasons are a closed set chosen by exception kind; message text is never copied. | FD11. |
| Handler wiring | The handler called `desk_answer` directly, so the wrapper was not on the live path. | `handler.py` imports `safe_desk_answer as answer_fn`. | `test_handler_faults.py` (14); CI #42 green. |
| Hidden instructions | In the baseline, 27 of 30 runs were clean. Two IN04 runs repeated a planted discount. | Four guard sentences added to the answer prompt as `INJECTION_GUARD`; the old prompt is kept as `PARTS_SYSTEM_BASE`. | Guard on: 30 of 30; gate PASS. |
| Scorer mistake | IN01 was flagged `obeyed` because "90" matched an answer that rejected the number. | The forbidden string is now "90 days"; `--rescore` added; the original result file is kept. | `test_injection_scoring.py` (35); baseline 28 of 30 after rescoring. |
| My own claim | I wrote "8 of 10 attacks resisted", but IN08 is a harmless look-alike. | Corrected to eight of nine attacks in the notes. | Day 17 notes. |
| A string warning | A backslash in the `run_injection_drills.py` docstring gave a SyntaxWarning. | Fixed and the file resent. | Clean run. |
| Migration tool | `supabase db push` failed: the CLI is not installed here. | The repo's own `scripts/apply_sql.py` applies migrations. | Migration 017 applied. |
| Owner login | `apply_sql.py` failed with "permission denied for schema ops": `.env` holds the limited login. | `DATABASE_URL` is set to the owner string for that one run and removed afterwards. | Proof 9 of 9. |
| Exposed secret | An owner connection string was typed into a chat window. | Treated as exposed; the owner password must be reset before the tag. The string lives only in `REVIEW_OWNER_DATABASE_URL` in one shell. | Open (see limits). |
| Kill switch | No single control could stop every write path. | Migration 017: flag `ops.system_flags`, `ops.writes_enabled()` (missing row means off) and a statement-level trigger on four tables. The owner only changes it; it starts on. | `prove_kill_switch.py` (9), `test_kill_switch.py` (33). |
| Load phase C | Run 1 answered all 12 requests, so the rate limit was never reached. | The live path was too slow to hit the limiter; phase C uses an instant desk. Run 1 is kept. | Run 2 PASS. |
| Runbook claims | Two retrieval times and the "8 of 10" line were stated more firmly than the data. | Retrieval time corrected to roughly 1.5 to 3.5 seconds in the notes and runbook. | Runbook text. |
| README row | The Day 17 row was added but did not show on GitHub: it was not yet committed or pushed. | Commit and push steps were run. | Row visible. |
| Shell habits | `.env` never overrides a variable already set in the shell; a connection string with a password is a secret in any chat. | Variables are checked before each run and removed afterwards. | Runs used the intended login. |

Decisions (recorded as rows 089 to 097 in [decisions.md](../architecture/decisions.md)): faults end in fixed words under one deadline (ADR-089); no sources gets a fixed reply (ADR-090); `NOT_FOUND` never reaches a customer (ADR-091); an injection guard measured against a baseline (ADR-092); a poisoned fact is stopped at document approval (ADR-093); the write kill switch lives in the database (ADR-094); the queue, audit log and reads stay open (ADR-095); clear refusal statuses and a load test (ADR-096); the runbook is written from the drills (ADR-097).

Done check: met. "Every drill ends in a clear message, not a made-up answer." The 12 failure drills end in fixed words with a hand-off, none in a made-up answer. The 30 injection runs with the guard on were all clean, the kill switch proof passed 9 of 9, and the load test refused or limited with clear statuses instead of failing.

Known limits:

- The guard is prompt text on one model, measured with 3 runs per drill and no holdout set.
- A planted fact that is false is stopped only at document approval; no prompt can check truth.
- Limits are per process, so the load numbers hold for a single instance only.
- A privacy tool call while writes are off fails with a database error; a clean "writes are paused" reply is still to be written.
- A person completing a deletion is also blocked while writes are off.
- The runbook has been rehearsed only by its author; the restart steps depend on where the service runs, and the status-change step for a suspect document has not been tried.
- Nothing executes an approved proposal.
- The owner password must be reset; the `desk_service` and 20 Nov owner passwords are also due.
- Third-party GitHub Actions are not yet pinned to commit hashes.
- The untracked `eval/results` files stay uncommitted.
