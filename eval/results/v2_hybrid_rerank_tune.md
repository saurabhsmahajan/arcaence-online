# Session 4 (12 Dec): hybrid search and reranking, tuning set only

Ruler: 44 answerable tuning questions (eval/golden_v2/tune.csv). The 30-question holdout is untouched.
"Top 5" and "top 8" mean every needed clause is inside that many results.

## Is the pool big enough?
Every needed clause is inside the top 50 of the three searches combined for 43 of 44 questions.
Only T14 is outside: its linking clause shares no words or meaning with the question.

## Fusion (reciprocal rank fusion, constant 60)
- Vector alone: 34 at top 5 (average score 0.83)
- Vector + full-text: 36
- Vector + BM25: 37
- All three: 37 at top 5, 38 at top 8 (average score 0.80)
- Look-alike, trap and tenant questions stayed perfect. No wrong look-alike ranked above the right clause.
- Fusion can bury a clause that only one method ranks well (T07).

## Reranking (cross-encoder reads question and clause together)
- Xenova/ms-marco-MiniLM-L-6-v2: top 5 36, top 8 38, average score 0.91, about 320 ms per question for 50 clauses.
- jinaai/jina-reranker-v1-turbo-en: top 5 33, top 8 37, average score 0.70, about 440 ms. Bigger, slower, worse here.
- Reranking lifts the best clause to the top but does not bring in the second clause of a multi-clause question.

## Quality against delay (MiniLM)
- Best 10 candidates: top 5 34, top 8 37, 57 ms (worse than no reranker)
- Best 20: 35 / 37, 107 ms
- Best 30: 36 / 38, 175 ms (same as 50)
- Best 50: 36 / 38, 319 ms
- Blend of fused order and reranked order, 50 candidates: top 5 36, top 8 40, 323 ms
- Blend, 20 candidates: top 5 35, top 8 38, 107 ms

## Decision (provisional)
Pool of 50 from vector, BM25 and full-text, fused. Rerank with MiniLM, blend with the fused order, pass the top 8.
Chosen for top 8 on purpose: at top 5 plain fusion is one question better.
The gain over fusion is two questions out of 44, chosen after seeing these questions, so it must be confirmed on the holdout in Session 11.
Do not use where answers must return in well under 0.3 s, or where nearly all questions need only one clause.

## Still unsolved at top 8
T11, T14, T18, T19 (multi-clause). Fusion and reranking do not fix them.
Next methods to try: splitting the question into parts, following links between clauses (Phase 4), graph route (Session 47).