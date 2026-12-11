| Metric | Product OS | Graphify | Traditional |
|---|---|---|---|
| Runs judged | 21 | 21 | 21 |
| Accuracy (correct = 1, partial = 0.5) | 95% | 98% | 93% |
| Fully correct | 90% | 95% | 86% |
| Wrong-source rate | 0% | 0% | 0% |
| Citation accuracy | 100% | 100% | 100% |
| Files opened (median) | 2 | 1 | 3 |
| Search calls, Grep + Glob (median) | 3 | 3 | 6 |
| Graph calls (median) | 0 | 1 | 0 |
| Denied tool calls (total) | 0 | 29 | 0 |
| Context tokens (median) | 43,579 | 174,551 | 76,067 |
| Time to answer, s (median) | 22 | 54 | 37 |
| Agent cost, USD (total) | 4.76 | 5.66 | 3.64 |

| Task | Product OS accuracy | Graphify accuracy | Traditional accuracy | Files opened (PO / Graphify / Trad., median) | Context tokens (PO / Graphify / Trad., median) | Time, s (PO / Graphify / Trad., median) |
|---|---|---|---|---|---|---|
| 1 | ✓ ✓ ✓ | ✓ ✓ ✓ | ✓ ✓ ✓ | 2 / 1 / 1 | 37,112 / 60,968 / 45,668 | 12 / 17 / 22 |
| 2 | ✓ ✓ ✓ | ✓ ✓ ✓ | ½ ½ ½ | 1 / 1 / 5 | 43,579 / 174,551 / 38,407 | 22 / 59 / 29 |
| 3 | ✓ ✓ ✓ | ✓ ✓ ✓ | ✓ ✓ ✓ | 2 / 1 / 3 | 29,243 / 48,337 / 117,148 | 15 / 20 / 45 |
| 4 | ✓ ✓ ✓ | ✓ ✓ ✓ | ✓ ✓ ✓ | 8 / 7 / 5 | 182,705 / 281,662 / 76,067 | 45 / 61 / 37 |
| 5 | ✓ ✓ ✓ | ✓ ✓ ✓ | ✓ ✓ ✓ | 2 / 1 / 1 | 43,205 / 59,370 / 37,384 | 15 / 20 / 20 |
| 6 | ½ ½ ✓ | ½ ✓ ✓ | ✓ ✓ ✓ | 6 / 4 / 3 | 171,434 / 205,025 / 152,262 | 46 / 55 / 50 |
| 7 | ✓ ✓ ✓ | ✓ ✓ ✓ | ✓ ✓ ✓ | 39 / 7 / 38 | 1,119,885 / 2,659,251 / 647,104 | 211 / 254 / 130 |

Re-graded after a rubric correction (original -> final):

| Task | Product OS | Graphify | Traditional |
|---|---|---|---|
| 2 | correct->correct correct->correct correct->correct | correct->correct correct->correct correct->correct | partial->partial partial->partial incorrect->partial |

- Accuracy with original grades: Product OS 95%, Graphify 98%, Traditional 90%
- Accuracy with final grades: Product OS 95%, Graphify 98%, Traditional 93%
