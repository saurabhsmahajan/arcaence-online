# v2 search methods on the tuning questions (Session 3, 11 Dec 2026)

Tuning set only (44 answerable questions of eval/golden_v2/tune.csv). The holdout is untouched.
A question counts as found only if every needed clause is in the top 5. Every method ran
through a company door, so each company saw only its own approved clauses.

Right clause in top 5 (average score):
- Vector search: 34 of 44 (0.83)
- Full-text search (Postgres, any-word match): 31 of 44 (0.64)
- BM25 (Python, one index per company): 31 of 44 (0.62)
- At least one of the three: 38 of 44

By question type, vector: single 9/10, multi 1/10, lookalike 10/10, trap 8/8, tenant 6/6.
Multi-clause questions: vector 1/10, full-text 2/10, BM25 3/10.
No method ranked a wrong look-alike above the right clause.

Not found by any method (all multi-clause): T11 T14 T15 T16 T18 T19.
Vector found 6 that BM25 missed; BM25 found 3 that vector missed (T04 T12 T20).

Decision: vector stays the main method. One keyword method joins it for fusion (Session 4);
full-text versus BM25 is decided by the fusion results.
Known limit: ten questions per type, so one question moves a type by ten points.