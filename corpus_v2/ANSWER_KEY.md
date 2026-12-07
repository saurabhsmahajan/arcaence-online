# Answer key: planted parsing traps (open only after your hand-check)

Results below were observed by running the v1 parser on these files in Claude's workspace on 7 Dec 2026.

| # | File | Planted trap | What the v1 parser did |
|---|------|--------------|------------------------|
| 1 | 11 payout policy (PDF) | Page 1 typed, page 2 a picture | Page 2 missing completely (clauses 2.1 to 2.4). No warning. |
| 2 | 12 API limits (PDF) | Table runs over two pages; column names only on page 1 | Last three rows form a chunk with numbers but no column names and no clause number. |
| 3 | 13 support policy (PDF) | Repeated header and footer; clause 1.5 split across pages | Header and footer text mixed into chunks. Clause 1.5 cut in two; the second half has no clause number. |
| 4 | 14 payout limits (Excel) | Column names in row 1, not rows 3 and 4 | USD and INR rows lost and used as column names. All other rows scrambled. |
| 5 | 15 retention policy (Word) | Tracked change, hidden text, table | Change and hidden text handled correctly (30 days, no internal note). Table flattened into one line. |
