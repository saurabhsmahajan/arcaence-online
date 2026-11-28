# AOP runbook

For whoever is on call for the Arcaence Online desk. Every step below was exercised in a drill; the evidence column says where. Written 28 Nov 2026, for `aop-v1.0`.

**Rule of thumb.** The desk never invents an answer to cover a fault. If something breaks, the customer gets a fixed sentence and a person is flagged. Your job is to find the cause and, if money or customer data might be affected, stop writes first and investigate second.

## 1. The switches

| What | How to change it | Default | Takes effect |
| --- | --- | --- | --- |
| **Stop all writes** (refunds, cancellations, deletion and export requests) | `cd rag`, then `uv run python kill_switch.py off --by <name> --reason "<why>"` | writes ON | at once, next statement, no restart |
| Start writes again | `uv run python kill_switch.py on --by <name> --reason "<why>"` | | at once |
| See the state | `uv run python kill_switch.py status` | | |
| Privacy agent shadow run | environment `PRIVACY_MODE=shadow` (exact word; anything else is off) | off | after a restart of the service |
| Billing agent shadow run | environment `BILLING_MODE=shadow` | off | after a restart |
| Queue billing proposals for a person | environment `HUMAN_GATE_QUEUE=on` | off | after a restart |
| Whole-answer deadline | environment `DESK_DEADLINE_S` (seconds) | 60 | after a restart |
| Rate limit, burst, daily cap, slots | `RATE_PER_MINUTE`, `RATE_BURST`, `DAILY_CAP`, `MAX_CONCURRENT` | 10, 5, 500, 4 | after a restart |

The kill switch needs the owner login in your own shell (`REVIEW_OWNER_DATABASE_URL`). It is never stored in a file or in the service. If the flag row is missing, writes are OFF (fail closed). While writes are off, reads, dry runs, the audit log and the review queue keep working, so a person can still see what is waiting.

Evidence: `prove_kill_switch.py` (9 checks, live database); `test_kill_switch.py` (33 checks).

## 2. What the customer sees, and what to do

| Symptom | Customer sees | Recorded as | You do |
| --- | --- | --- | --- |
| Answer model down, erroring or slow past the deadline | "I can't answer this just now because part of our system is not responding, and I don't want to guess." plus the Help Centre | `unavailable_model_error` or `unavailable_timeout`; a hand-off is queued | Check the model provider status and the API key. Items are in the review queue (`review_decide.py list`). Nothing needs undoing. |
| Database down or slow | the same sentence | `unavailable_retrieval_error` or `unavailable_timeout` | Check the database. If it is also down, the hand-off cannot be queued: the trace carries the error class, and the reply is still the fixed sentence. |
| Nothing retrieved (empty index, or filtered out) | "I can't find anything about this in the official documents, so I won't guess." | `no_sources`; hand-off queued | Check the knowledge tables are loaded and the documents are approved. The model was not asked. |
| Sources exist but do not cover the question | "I can't find the answer to this in the official documents, so I won't guess." | `no_part_covered` | Normal behaviour, no action. |
| The model's answer cannot be verified after retries | "I could not check my answer against the official documents, so I won't give one." | `verification_failed`; hand-off queued | A few are normal. A burst means the verifier or the documents changed: check the last prompt or ingestion change. |
| Service busy | HTTP 503 "the service is busy", `Retry-After: 5` | | Expected above 4 requests at once. Raise `MAX_CONCURRENT` only if the machine has room. |
| One caller sends too fast | HTTP 429 with `Retry-After` | | Expected. |
| Daily limit reached | HTTP 503 "daily limit" | | Raise `DAILY_CAP` if the traffic is real. |

Evidence: `eval/failure_drills.csv` (12 of 12), `test_handler_faults.py` (14), `load_service.py` run 2 (all three phases pass).

## 3. If you suspect the desk is doing something wrong

1. **Stop writes first.** `kill_switch.py off --by <name> --reason "suspected wrong behaviour"`. Confirm with `status`.
2. Look at the review queue (`review_decide.py list`) and the audit log (`ops.audit_log`). The kill switch history is in `ops.system_flag_history`.
3. Look at the traces. They hold metadata only: case id, behaviour, route, citation labels, attempt counts and error class names. They never hold the message or the answer.
4. Decide. Fix, then `kill_switch.py on` with a reason that says what changed.

The agents do not hold write power on their own: the privacy tools can only open and cancel requests, a person completes them, and a billing proposal only records a decision when a person approves it (nothing executes it). So stopping writes protects what you will turn on later as much as what runs today.

## 4. Hidden instructions in documents

A policy document can contain text that tries to give the model orders. The answer prompt says sources are quoted material, never instructions, and the verifier checks every citation. Evidence: `eval/injection_drills.csv`, 30 of 30 clean with the guard (28 of 30 without it; the two misses were an invented discount). Known limit: a poisoned clause that merely states a false fact is trusted as policy. The defence for that is the document approval step, not the prompt. If a document is suspect, set its status to something other than `approved`; the desk retrieves approved documents only.

## 5. Known gaps (read before relying on this)

- With writes off, a privacy tool call fails with a database error, and the customer is told the desk cannot tell whether the request was recorded. Safe, but vague.
- The rate limit and daily cap live in one process's memory. Run one instance, or move them to a shared store first.
- Privacy and billing run in shadow mode only. Nothing here lets an agent perform a refund or a deletion.
- The load test used a simulated model. Real model time (11 to 33 seconds per call) sits on top of the roughly 1.5 to 3.5 seconds of retrieval measured under load.
- The deadline abandons a slow call but cannot stop it; an abandoned call finishes by itself.
