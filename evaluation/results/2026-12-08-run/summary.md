| Metric | Product OS | Traditional |
|---|---|---|
| Runs judged | 21 | 21 |
| Accuracy (correct = 1, partial = 0.5) | 95% | 90% |
| Fully correct | 90% | 81% |
| Wrong-source rate | 0% | 0% |
| Citation accuracy | 100% | 100% |
| Files opened (median) | 2 | 2 |
| Search calls, Grep + Glob (median) | 7 | 9 |
| Context tokens (median) | 77,519 | 103,494 |
| Time to answer, s (median) | 37 | 36 |
| Agent cost, USD (total) | 4.79 | 3.83 |

| Task | Product OS accuracy | Traditional accuracy | Files opened (PO / Trad., median) | Context tokens (PO / Trad., median) | Time, s (PO / Trad., median) |
|---|---|---|---|---|---|
| 1 | ✓ ✓ ✓ | ✓ ✓ ✓ | 0 / 1 | 29,769 / 48,670 | 10 / 23 |
| 2 | ✓ ✓ ✓ | ½ ½ ½ | 0 / 1 | 42,833 / 48,011 | 37 / 32 |
| 3 | ✓ ✓ ✓ | ✓ ✓ ✓ | 2 / 2 | 77,519 / 134,292 | 27 / 40 |
| 4 | ✓ ✓ ✓ | ✓ ✓ ✓ | 7 / 5 | 154,242 / 103,494 | 40 / 35 |
| 5 | ✓ ✓ ✓ | ✓ ✓ ✓ | 1 / 1 | 29,909 / 31,094 | 17 / 16 |
| 6 | ½ ½ ✓ | ✓ ½ ✓ | 5 / 2 | 128,949 / 161,698 | 49 / 47 |
| 7 | ✓ ✓ ✓ | ✓ ✓ ✓ | 45 / 34 | 1,238,558 / 785,490 | 235 / 151 |

Re-graded after a rubric correction (original -> final):

| Task | Product OS | Traditional |
|---|---|---|
| 2 | correct->correct correct->correct correct->correct | partial->partial partial->partial incorrect->partial |
| 4 | incorrect->correct partial->correct incorrect->correct | correct->correct correct->correct correct->correct |
| 6 | correct->partial correct->partial correct->correct | correct->correct correct->partial partial->correct |

- Accuracy with original grades: Product OS 88%, traditional 88%
- Accuracy with final grades: Product OS 95%, traditional 90%
