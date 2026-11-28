# Arcaence Online Project (AOP)

A base project for building agentic AI on a web platform. It starts with a RAG service, an MCP server and a multi-agent support desk for a fictional platform, **Arcaence Online**, and will grow in layers: evals, observability, security, governance and cloud.

> **Everything here is synthetic.** Arcaence Online is fictional. Its terms, fees, emails, notes and customers are invented for testing. They are not real terms of any real company. Results are directional: synthetic data, small test sets, one reviewer.

## The idea

Three layers, one problem:

| Layer | Job | Question it answers |
|---|---|---|
| RAG | Reads approved policy, answers with citations, refuses when the policy is silent | What does the policy say? |
| MCP server | Returns live facts and performs actions inside role limits | What is true for this customer, and what may be done? |
| Multi-agent desk | Routes cases, combines policy and facts, sends risky actions to a human | How is a whole case resolved safely? |

## Status

| Part | Status |
|---|---|
| Phase 0: synthetic corpus, traps list, core golden set | Done |
| RAG (ingestion, grounding, access control, evals, service) | In progress (ingestion, grounding, verified answers and access control done, gate G1 met; evals in CI, review queue, service wrapper, container and tracing done, gate G3 met; failure drills 12 of 12, hidden-instruction guard measured, write kill switch proved on the real database, light load test and runbook done) |
| MCP server | In progress (read tools, masking, fixed role, write tools, privacy tools, accessibility tool, policy server, resource and prompt, attack harness and Inspector evidence done) |
| Multi-agent desk | In progress (triage, billing and privacy agents built and running in shadow mode, 27 desk cases end to end, the human gate shown through the handler on the real database; every desk fault ends in fixed words and a hand-off; evidence for G4 and G5 recorded; G6 scorecard built and says met: plain 17/76 against full RAG 76/76, 31 of 32 MCP attacks blocked with 1 known gap, 0 wrong actions in 27 desk cases) |

Target for the first version (AOP v1): 30 November 2026. The plan is gate-based: G1 (RAG foundation), G2 (MCP attack harness), G3 (RAG eval in CI and review queue), G4 and G5 (desk and human gate), G6 (one scorecard across all three).

## What is in the repo now

```
corpus/      synthetic policy files in nine formats, deliberately messy
  official/      current terms (v3) and the official fees PDF
  superseded/    old terms (v2)
  drafts/        an unpublished Word draft
  notes/         meeting notes
  emails/        a staff email
  spreadsheets/  a Finance working sheet with a hidden tab
  scans/         a scanned page and a phone photo (OCR needed)
eval/        the traps list, scoring rules and 40-question core golden set
```

Planned: `rag/`, `mcp/`, `multiagent/`, `supabase/`, `docs/` and CI workflows, then layers for evals, observability, security, governance and AWS.

## Tests were written before the code

The traps list and the answer key were committed before any code existed. These commits are in my earlier repo, `arcaence-labs`, and their dates are the evidence:

| Commit (17:28 to 17:48 IST, 11 Nov 2026) | What it added |
|---|---|
| [bf42eae](https://github.com/saurabhsmahajan/arcaence-labs/commit/bf42eae) | Current terms of service (v3) |
| [5cda8ac](https://github.com/saurabhsmahajan/arcaence-labs/commit/5cda8ac) | Superseded v2, meeting notes, staff email |
| [7339152](https://github.com/saurabhsmahajan/arcaence-labs/commit/7339152) | Word draft, fees PDF, fees working sheet |
| [0d3ec48](https://github.com/saurabhsmahajan/arcaence-labs/commit/0d3ec48) | Scanned page and phone photo |
| [083ace1](https://github.com/saurabhsmahajan/arcaence-labs/commit/083ace1) | Core golden set and traps list |

## Known limits (stated up front)

No real customers or traffic, one reviewer instead of a team, no legal review of what the bot may say, and test cases written by me. The goal is a tested prototype with a clear gap list, not a claim of production readiness.

## Rules for this repo

- Synthetic data only.
- No secrets in commits. Copy `.env.example` to `.env` and fill it in locally; `.env` is ignored.

## Architecture

The architecture is built in versions, one file per version, plus a log of every decision. Each version has a plain-language explanation at the bottom for readers new to the project.

| Version | Date | What it shows |
| --- | --- | --- |
| [v0.1 Foundations](docs/architecture/v0.1-foundations.md) | 11 Nov 2026 | Corpus, evaluation set and database connection. The RAG pipeline is planned. |
| [v0.2 Ingestion](docs/architecture/v0.2-ingestion.md) | 12 Nov 2026 | Loaders for every format, OCR, one record per file, duplicate check, findings log. |
| [v0.3 Chunking and routing](docs/architecture/v0.3-chunking-and-routing.md) | 13 Nov 2026 | Clause-level chunks, local embeddings, vector index, price and policy routing. Status filter and answers are planned. |
| [v0.4 Cited answers and evaluation](docs/architecture/v0.4-cited-answers-and-evaluation.md) | 13 Nov 2026 | Cited answers with a code verifier, status filter before ranking, additive routing, golden-set scorer and saved baseline |
| [v0.5 Structured answers and verified retry](docs/architecture/v0.5-structured-answers-and-verified-retry.md) | 14 Nov 2026 | Schema-constrained answers, one verifier gating every answer, bounded retry with feedback, safe refusal, structured_v1 results |
| [v0.6 Failure diagnosis and the statute tier](docs/architecture/v0.6-failure-diagnosis-and-statute-tier.md) | 17 Nov 2026 | Three diagnosed retrieval failures, pointer expansion, statute tier, strict refusal, probe and recall tools, full run 76/76 |
| [v0.7 Access control and frozen contracts](docs/architecture/v0.7-access-control-and-frozen-contracts.md) | 18 Nov 2026 | Customer tables with row-level security, one guarded door to the policy knowledge, locked knowledge tables, frozen clause ids and answer schema, simulated-login tests, gate G1 met |
| [v0.8 MCP read tools and a launch-fixed role](docs/architecture/v0.8-mcp-read-tools-and-launch-fixed-role.md) | 19 Nov 2026 | An MCP server with three read tools, a read-only database login, PII masking in the server, a role fixed at launch, four layers that refuse a write, and a stdio done check |
| [v0.9 MCP write tools, dry run, token, cap and audit](docs/architecture/v0.9-mcp-write-tools-dry-run-token-cap-audit.md) | 20 Nov 2026 | Two write tools offered only to a write role, a dry run and a single-use token bound to the arguments, a cumulative refund cap, a required policy clause, a server-owned write schema and an append-only audit log. |
| [v0.10 MCP privacy tools, policy server, resource and prompt](docs/architecture/v0.10-mcp-privacy-tools-policy-server-resource-prompt.md) | 21 Nov 2026 | Privacy requests that only a person can finish, a deletion process enforced by the database with a 7-day cooling-off, a counts-only export, a narrow accessibility door, a separate policy server with its own login, and a refund-limits resource and investigation prompt built from one source. |
| [v0.11 MCP attack harness and Inspector evidence](docs/architecture/v0.11-attack-harness-and-inspector-evidence.md) | 22 Nov 2026 | 32 attacks in six families against the real servers, a pass rule that needs a refusal and unchanged tables, three fixed defects (non-ASCII ids, odd amounts, a date-time schema bug) and the evidence for gate G2. |
| [v0.12 Phase 3 evals, the desk pipeline and the CI gate](docs/architecture/v0.12-phase-3-evals-desk-pipeline-and-ci-gate.md) | 23 Nov 2026 | A classifier that sorts vague, hostile and multi-part messages before retrieval, a desk that answers, asks, escalates or answers in parts, fixed text for risky sentences, rule-based scoring with an unsupported-claim rate that fell from 23.3% to 0.0%, and a GitHub Actions gate with a read-only database login. |
| [v0.13 Case IDs, the review queue, the desk service, the container and tracing](docs/architecture/v0.13-case-id-review-queue-desk-service-container-and-tracing.md) | 25 Nov 2026 | A server-made case ID on every reply, a review queue whose states the database enforces, a least-privilege service login, a keyed service with rate limit, daily cap and concurrency limit, a container with no secrets baked in, metadata-only Langfuse traces, a reply that never promises a review that did not happen, and gate G3 met. |
| [v0.14 The triage agent, the typed handoff and shadow mode](docs/architecture/v0.14-triage-agent-typed-handoff-and-shadow-mode.md) | 27 Nov 2026 | A triage agent that decides who handles a message and never what to do, with no tools and no customer data, a typed handoff checked in code (a bad fact is dropped, a broken shape falls back), shadow mode that leaves a routing note and never changes the reply, a routing golden set scored by cost of error (dev 25 of 25, fresh holdout 15 of 15), and triage metadata in the traces. |
| [v0.15 The billing agent, shadow mode for money and the human gate](docs/architecture/v0.15-billing-agent-human-gate-and-shadow-mode.md) | 28 Nov 2026 | A billing agent where the model decides what to do and code owns identity, the token, the commit and the reply, hard limits kept in the MCP server, four outcomes where a fault never counts as correct, a pre-registered billing eval (dev 10 of 10 on three runs, holdout 4 of 4 run once, ten desk cases 10 of 10), shadow mode in a rolled-back transaction, and a person's decide script proven on the real database. |
| [v0.16 The privacy agent, 27 desk cases and the human gate through the handler](docs/architecture/v0.16-privacy-agent-desk-cases-and-human-gate-through-the-handler.md) | 28 Nov 2026 | A privacy agent whose tools take no arguments and whose case is one action, four outcomes read from the tool by code, a privacy eval scored from the request tables (dev 11 of 11 after one prompt fix, holdout 5 of 5 run once), fixed reply words that never say deleted or sent, shadow mode, 17 privacy desk cases (27 with billing), a handler switch that queues a billing proposal in the real review queue, and the human gate shown through the handler (11 of 11 steps). |
| [v0.17 Failure drills, the injection guard, the write kill switch and a load test](docs/architecture/v0.17-failure-drills-injection-guard-kill-switch-and-load-test.md) | 28 Nov 2026 | Every desk fault ending in fixed words and a hand-off under one deadline (12 of 12 drills), nothing-retrieved decided by code, a prompt guard against instructions hidden in documents measured with planted attacks (28 of 30 clean without it, 30 of 30 with it, desk gate unchanged), a database kill switch that fails closed and was proved on the real database (9 of 9), a load test where the service answers or sheds with clear statuses, and a runbook written from the drills. |
| [v0.18 The G6 scorecard: plain prompt against full RAG, MCP attacks and desk wrong actions](docs/architecture/v0.18-g6-scorecard-plain-vs-rag-mcp-attacks-and-desk-wrong-actions.md) | 29 Nov 2026 | One scorecard with three columns and rules committed before they were counted, the three-mode comparison re-run on current code, MCP attacks run again (31 blocked, 1 known gap), a desk wrong-action rate with an upper bound, a tested builder whose exit code is the gate, and the limits printed on the card. |

Decisions and their trade-offs: [decisions.md](docs/architecture/decisions.md).

## Notes

Study notes written as each part of the build is completed. Each concept is explained in plain language, with why it is needed, how it was built here, and the architect's view.

| Day | Notes | Covers |
| --- | --- | --- |
| Day 1 (11 Nov) | [Foundations](docs/notes/day-01-foundations.md) | Workflow vs agent, RAG, source authority, loaders, embeddings, structured data, clause IDs, evaluation first, controls, engineering foundations. |
| Day 2 (12 Nov) | [Ingestion hardening](docs/notes/day-02-ingestion.md) | Faithful extraction, prompt injection, OCR, one record contract, duplicates, findings as tests. |
| Day 3 (13 Nov) | [Chunking, embeddings and routing](docs/notes/day-03-chunking-embeddings-routing.md) | Chunking, clause IDs and the registry, embeddings, vector index, repeatable loading, routing by data type, similarity versus authority, prices kept out of vectors. |
| Day 4 (13 Nov) | [Cited answers, verification and the first baseline](docs/notes/day-04-cited-answers-verification-baseline.md) | Grounded answers, code verifier, status filter, hybrid routing, golden-set baseline and after-fix numbers |
| Day 5 (14 Nov) | [Structured answers, verification and retry](docs/notes/day-05-structured-answers-verification-retry.md) | Answer schema, refusal as a field, one verifier reused, bounded retry with feedback, safe refusal, stub-model tests, structured_v1 results and their caveats |
| Day 6 (17 Nov) | [Retrieval failures, diagnosis and fixes](docs/notes/day-06-retrieval-failures-diagnosis-fixes.md) | Failure families, probing, recall without a model, status filter, pointer expansion, statute tier, characterization tests, collateral effects, strict refusal, full run 76/76 |
| Day 7 (18 Nov) | [Access control, the guarded door and frozen contracts](docs/notes/day-07-access-control-guarded-door-contracts.md) | Row-level security, roles that bypass it, security-definer helper, the guarded door, least privilege, simulated-login tests, frozen reference test, contracts and drift test. |
| Day 8 (19 Nov) | [MCP read tools, masking and a fixed role](docs/notes/day-08-mcp-read-tools-masking-fixed-role.md) | MCP servers and tool contracts, a read-only database role, least privilege, defence in depth, PII masking, schema validation, role fixed at launch, fail closed, and three real 2025 incidents behind the decisions. |
| Day 9 (20 Nov) | [MCP write tools, dry run, single-use token, cap and audit](docs/notes/day-09-mcp-write-tools-dry-run-token-cap-audit.md) | Write tools versus read tools, dry run, single-use token bound to the arguments, cumulative cap, clause required, audit log, server-owned write database, savepoints, advisory lock, replay, fail closed, and four real cases behind the decisions. |
| Day 10 (21 Nov) | [Privacy tools, policy server, resource and prompt](docs/notes/day-10-privacy-tools-policy-server-resource-and-prompt.md) | Privacy requests that a person must finish, human approval and a 7-day cooling-off, a deletion process enforced by the database, counts-only export, a narrow security-definer door, a separate policy server, tools versus resources versus prompts, and three real cases behind the decisions. |
| Day 11 (22 Nov) | [Attack harness, Inspector evidence and gate G2](docs/notes/day-11-attack-harness-inspector-evidence-and-gate-g2.md) | Adversarial testing, the refused-and-unchanged pass rule, KNOWN gaps, ASCII-only input, output schema as a contract, client versus server checks, and three real cases behind the decisions. |
| Day 12 (23 Nov) | [Phase 3 evals, the desk pipeline and the CI gate](docs/notes/day-12-phase-3-evals-the-desk-pipeline-and-the-ci-gate.md) | Versioned golden sets, a classifier with a safe fallback, fixed text for risky sentences, parts answers, deterministic scoring and the unsupported-claim rate, judges kept on a leash with a blind check, dev versus holdout, a CI gate with a least-privilege login, and real cases (Air Canada, Chevrolet, tj-actions) behind the decisions. |
| Day 13 (24 Nov) | [Case IDs, the review queue, the desk service, containers and tracing](docs/notes/day-13-notes-case-id-review-queue-desk-service-containers-and-tr.md) | Server-made case IDs with a trace ID derived from them, a human review queue where approval only records a decision, a least-privilege service login, service controls (key, rate limit, daily cap), a container with no secrets baked in, metadata-only tracing in four layers, a reply that never promises a review that did not happen, and real cases (Replit, Capital One, Air Canada, Meta Ireland, tj-actions) behind the decisions. |
| Day 14 (25 Nov) | [The triage agent, typed handoffs, shadow mode and honest evaluation](docs/notes/day-14-triage-agent-typed-handoffs-shadow-mode-honest-eval.md) | A triage agent that decides who handles a message and never what to do, least privilege with no tools and no customer data, a typed handoff checked in code (a bad fact is dropped, a broken shape falls back), the message treated as data, a routing golden set scored by cost of error, dev versus holdout with a burned holdout replaced, shadow mode that leaves a routing note and never changes the reply, and real cases (EchoLeak, Mata v. Avianca, CrowdStrike, Epic Sepsis Model) behind the decisions. |
| Day 15 (26 Nov) | [The billing agent, tools, shadow mode and the human gate](docs/notes/day-15-billing-agent-using-search-policy-and-mcp-tools.md) | A bounded agent loop where the model proposes and code decides, identity supplied by the caller, hard limits in the tool and judgement in the agent, four exact outcomes where a fault never counts as correct, dev versus holdout with pre-registered labels, prompt fixes instead of label changes, shadow mode in a rolled-back transaction, fixed reply words, a review queue the database controls, and real cases (Air Canada, Knight Capital, Replit, TSB, Barings, Therac-25) behind the decisions. |
| Day 16 (27 Nov) | [The privacy agent, desk cases and the human gate through the handler](docs/notes/day-16-privacy-agent-desk-cases-and-human-gate-through-the-handler.md) | Tools with no arguments so the model cannot name a customer, one action per case, closed outcomes where tool text is never read, scoring from request-table effects instead of the agent's claims, messages treated as data, a prompt fix tested on a fresh holdout row, fixed reply words that never say deleted or sent, exact-word shadow switches that are off by default, desk cases where the classifier can stop a message first, the billing proposal queued through the handler for a person to decide as the owner, and real cases (Pavur GDPR requests, Air Canada, Chevrolet chatbot, Replit, Knight Capital, Barings, Therac-25) behind the decisions. |
| Day 17 (28 Nov) | [Failure drills, hidden instructions, the kill switch, the load test and the runbook](docs/notes/day-17-failure-drills-injection-kill-switch-load-test-runbook.md) | Every fault ending in fixed words under one deadline, nothing-retrieved decided by code, planted instructions in documents measured with and without a guard, a poisoned fact stopped at document approval rather than in the prompt, a database kill switch that fails closed and was proved on the real database, load shed with clear statuses, a runbook written from the drills, and real cases (Air Canada, indirect prompt injection and EchoLeak, Knight Capital, MiFID II kill functionality, AWS timeouts, Google SRE overload) behind the decisions. |
| Day 18 (29 Nov) | [The G6 scorecard: plain prompt against full RAG, MCP attacks and the desk wrong-action rate](docs/notes/day-18-g6-scorecard-plain-vs-rag-mcp-attacks-desk-wrong-actions.md) | Scorecard rules committed before the last two columns were counted, the three-mode run repeated on current code (plain 17/76, rag_on 76/76, filter on against off within noise), 31 of 32 MCP attacks blocked with D7 listed as a known gap, 0 wrong actions in 27 desk cases with an upper bound of about 10.5%, a tested card builder whose exit code is the gate, and real cases (COMPare, the legal research tools study, the rule of three, GSM1k, EU AI Act Article 15) behind the decisions. |

Findings from the ingestion work: [phase-1-ingestion.md](docs/build-logs/phase-1-ingestion.md).

Findings from the Phase 2 work (in progress): [phase-2-answering.md](docs/build-logs/phase-2-answering.md).

Findings from the RAG Phase 3 work: [rag-phase-3-evals-and-desk.md](docs/build-logs/rag-phase-3-evals-and-desk.md).

Findings from the RAG Phase 4 and 5 work: [rag-phase-4-5-service-and-tracing.md](docs/build-logs/rag-phase-4-5-service-and-tracing.md).

Findings from the desk triage agent work: [desk-triage-agent-and-shadow-mode.md](docs/build-logs/desk-triage-agent-and-shadow-mode.md).

Findings from the desk privacy agent work: [desk-privacy-agent-and-human-gate.md](docs/build-logs/desk-privacy-agent-and-human-gate.md).

## Blogs

Posts on the Arcaence blog that tell this project as a story. Each link is added when the post is published.

| # | Post | Status |
| --- | --- | --- |
| 1 | [Define Good Before You Build: The Test Is the Requirements Document](https://www.arcaence.com/p/define-good-before-you-build-the) | Published |
| 2 | [What a RAG system must know before it answers](https://www.arcaence.com/p/what-a-rag-system-must-know-before) | Published |
