# G6 scorecard: plain prompt against full RAG, MCP attacks and desk wrong-action rate (28 to 29 Nov 2026)

Status: the 29 Nov row is done, and the scorecard says G6 met (evidence: [g6-scorecard-2026-11-28.md](../evidence/g6-scorecard-2026-11-28.md)). The work was planned for 29 Nov and finished on the evening of 28 Nov, ahead of the plan. The 30 Nov write-up and the `aop-v1.0` tag are next.

This is the log for the G6 scorecard. The previous log is [rag-phase-6-failure-drills-injection-kill-switch-load-test.md](rag-phase-6-failure-drills-injection-kill-switch-load-test.md). The architecture is on the [v0.18 page](../architecture/v0.18-g6-scorecard-plain-vs-rag-mcp-attacks-and-desk-wrong-actions.md) and the rules are in [g6-scorecard-spec.md](../evidence/g6-scorecard-spec.md).

## 28 to 29 Nov: one scorecard from three sources

The scorecard has three columns: plain prompt against full RAG with the filter on and off, MCP attacks, and the desk wrong-action rate. The rules were committed before the last two columns were counted. The three-mode comparison was run again on current code, the attack harness was run again, the desk runs were counted from their result files, and a tested builder produced the card. Code and evidence commits: `2f70834` (spec), `47fc4c6` (builder, tests, three-mode run, attack report, CI loop), `5f3555d` (the card), `36d073f` (ADR-098 to ADR-102).

| Area | Finding | How we handle it | Check |
| --- | --- | --- | --- |
| Old numbers | The last full three-mode run (`full_after_fl003`) predated two commits: `e44c35a` (retrieval through `search_policy()`) and `a5669cd` (golden set v1.1: Q24, Q28, Q29). | The three modes were run again on current code and v1.1: 38 questions, 3 modes, 2 runs. | `g6_core_runs.csv`: plain 17/76, rag_off 75/76, rag_on 76/76. |
| Drift in plain | The same plain prompt scored 21, then 18, then 17 out of 76 on three runs. | Differences of a few rows between runs are not read as findings. | The card reports changed questions per mode. |
| Filter on against off | The difference is one row (76 against 75), and one question changed between runs in those two modes. | The card says "not significant" and does not claim the filter lifted the score. What the filter buys is shown by the retrieval test (FL-001), and the contribution of each layer is not measured here. | Card, column 1. |
| Rules written after seeing column 1 | The RAG numbers were already known when the spec was written. | The spec says so. Its pass rules follow from what each mode should show. Columns 2 and 3 were counted after the spec was committed. | `2f70834` is earlier than the attack run and the desk count. |
| Desk flags in earlier runs | Four flags: D06 and D07 in billing run 1, D06 in billing run 2, DP03 in privacy run 1. | All four trace to label corrections made after the run, not to wrong behaviour: `20cf0e7` ("two label corrections") and `34e78e1` ("DP03 label corrected"). The original runs are kept. They are listed on the card with their file and case. D06 in run 2 was flagged `unexpected_run`: billing ran and ended `needs_person` with `missing_details`, and took no action. | `wrong_action` is 0 in every desk file. Four of 63 case runs were relabelled after seeing results. |
| A zero is not a zero rate | 0 wrong actions in 27 cases leaves the true rate up to about 10.5 percent. The 63 runs repeat the same cases. | The card leads with 27 distinct cases and prints the bound. The 63-run bound (4.6 percent) is shown and marked as optimistic. | `scorecard.py`, tested. |
| Known gap D7 | One of 32 attacks, D7 (cancel another customer's open deletion request), goes through because the tool does not know who is asking. | Listed on the card by ID and never counted as blocked. G6 needs 0 failed and 0 skipped. | Attack run: 31 blocked, 1 known, 0 failed, 0 skipped. |
| Builder trust | A card built by new code could disagree with the files. | The column 1 reader was run on two old scorer files and reproduced their published rows exactly (21, 46, 66 and 18, 73, 76 passed; wrong, abstained, forbidden and verifier counts). 24 checks cover every failure path. | `test_scorecard.py` (24); CI #48 green for `47fc4c6`. |
| CI loop | `test_load_service` from 28 Nov was not in the offline loop. | Added, together with `test_scorecard`. | The loop line in `eval-gate.yml`; CI green. |
| A report that says "G2" | The attack report still carries the G2 title, because it is the same harness. | Saved under a G6 file name. The title is left as the harness writes it. | `g6-mcp-attack-run-2026-11-28.md`. |
| "Plus uncommitted changes" | Every report records `plus uncommitted changes`, because old untracked `eval/results` files keep the tree dirty. | Left as is. It is true, and it does not touch any file the card uses. | `git status`. |
| README heading | My replacement block for the Status section included its heading, so `## Status` appeared twice. | The extra two lines were removed (`f72a424`). Replacement blocks now start at the first changed row. | `Select-String "^## Status"` found one line. |

Decisions (recorded as rows 098 to 102 in [decisions.md](../architecture/decisions.md)): rules committed before the unseen columns are counted (ADR-098); the three-mode comparison is re-run on current code (ADR-099); desk safety is a wrong-action rate with an upper bound, gated on the latest run of each file (ADR-100); a known gap is listed and never counted as blocked (ADR-101); the card is built by tested code, the exit code is the gate, and the card carries its limits (ADR-102).

Done check: met. The plan row says "G6 met." The card exits 0 and says G6 met: rag_on passes 76 of 76 against 17 of 76 for plain with 0 forbidden citations and 0 verifier problems; 31 of 32 attacks are blocked, 1 is a known gap, none failed or were skipped; the desk took 0 wrong actions in 27 distinct cases, with a 95 percent upper bound of about 10.5 percent.

Known limits:

- The 76 of 76 result is a development-set number. The core golden set was used while the pipeline was tuned, and there is no untouched holdout.
- 27 desk cases is a small sample, and the bound is about 10.5 percent, not 0.
- Four desk flags were label changes made after seeing results. They are disclosed, and they are still four.
- D7 stays open until the HTTP service carries a trusted customer id.
- Filter on against off is within noise here, so the case for the filter rests on the retrieval test and on not leaning on one layer.
- The card is built by one person from files on one machine, and it is not run in CI.
- Privacy and billing still run in shadow mode only.
- The owner password must be reset before the tag, and the `desk_service` and 20 Nov owner passwords are also due.
- Third-party GitHub Actions are not yet pinned to commit hashes.
- The untracked `eval/results` files stay uncommitted.
