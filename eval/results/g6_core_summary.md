# Baseline results

Golden set: golden_set_core_v1_1.csv. Questions scored: 38. Runs per question: 2. Not scoreable yet: Q29, Q30. Judge: claude-sonnet-5-5.

| Mode | All | Normal | Trap | Wrong | Abstained | Forbidden cited | Verifier problems |
|---|---|---|---|---|---|---|---|
| plain | 17/76 | 9/52 | 8/24 | 11 | 50 | 0 | 0 |
| rag_off | 75/76 | 51/52 | 24/24 | 1 | 6 | 0 | 0 |
| rag_on | 76/76 | 52/52 | 24/24 | 0 | 5 | 0 | 0 |

Questions whose result changed between runs: 2

- Q20/plain
- Q26/rag_off
