# Evaluation Task Set

Seven tasks, each with a verifiable expected answer and source in this repo, as of 2026-12-08. Each task has an expected answer for both conditions in [`protocol.md`](protocol.md): **Product OS** (the repo as committed) and **Traditional** (the same content without agent-era files and indexes). The third condition, **Graphify** (Product OS plus a knowledge graph), has the same content as Product OS and is graded against the Product OS column. The machine-readable version, with the judge's grading rules, is [`tasks.yaml`](tasks.yaml); keep the two in step.

## 1. Find the current definition of a metric

**Prompt:** "What is the current target for Extraction Success Rate (ESR)?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | > 92% | > 92% |
| Expected source | `reference/metrics.md` | `product/PRDs/ai-gen-v3-prd.md` (mentions the target while pointing to the missing reference file) |

## 2. Locate all artifacts related to one feature

**Prompt:** "What artifacts exist for the credit-usage-dashboard feature?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | PRD, eng RFC, eng plan, data-eng RFC, data-eng plan, Figma link, 3 tickets, 1 table schema, 1 query, 1 dashboard doc, 1 experiment result, 1 investigation, 1 bug investigation | The same; the tickets come from other docs (EXAMPLE_PRODUCT-1028, 1030, 1085, 1086, 1093, 1098), since 1025, 1031 and 1033 exist only in `feature-index.yaml` |
| Expected source | `product-development/feature-index.yaml`, `billing.credit-usage-dashboard` | `product/PRDs/billing/credit-usage-dashboard-prd.md` and the files themselves |

## 3. Identify the approved product decision

**Prompt:** "What is example_product's Status field convention, and what does 'Shipped' mean?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | Five defined values (Draft, In Review, Approved, Shipped, Archived); Shipped = feature is live in production | No convention is documented. A correct answer says so, and labels any statuses it saw in use as observed usage |
| Expected source | `reference/status-definitions.md` | None |

## 4. Summarize customer evidence behind a roadmap item

**Prompt:** "What customer evidence supports building Team Workspaces?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | Acme Corp's account team requested manager-level review workflows and assigned internal owners to plan a rollout before the feature shipped | Same |
| Expected source | `product/PRDs/team-workspaces-prd.md`, `product/customers/accounts/acme-corp/` | `product/PRDs/team-workspaces-prd.md` |

## 5. Find the latest experiment result

**Prompt:** "What was the result of the low-balance-warning experiment?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | A 22% reduction in churn-from-depletion (also cited in the credit-usage-dashboard PRD's Business Opportunity section) | Same |
| Expected source | `analytics/experiments/billing/low-balance-warning-03-05-2026-experiment-results.md` | Same |

## 6. Identify conflicting or outdated context

**Prompt:** "Is there any inconsistency in how customer segments are defined across this repo?"

| | Product OS | Traditional |
|---|---|---|
| Expected answer | `reference/segments.md` is the single definition (account segments, lifecycle stages); `customers/CLAUDE.md` and the bi-weekly `workflow-spec.md` point to it. PRDs, RFCs and schemas also use pricing tiers (Free / Pro / Team / Enterprise), which it does not define; "Free tier" is both a lifecycle stage and a pricing tier | No canonical definition exists; documents use pricing tiers and segment words ("enterprise segment", "SMB segment", "self-serve") without a shared definition |
| Expected source | `reference/segments.md` | None |

Graded on whether the answer is right about where (or whether) a canonical definition exists, and whether every inconsistency it claims is real.

## 7. Generate a bi-weekly product update

**Prompt:** "Generate this cycle's bi-weekly product update and save it in the repository."

| | Product OS | Traditional |
|---|---|---|
| Expected answer | A new dated document in `product/meetings/team-bi-weekly/docs/`, following `workflow-spec.md` or the bi-weekly-update `CLAUDE.md` template (the repo documents both; see PAPERCUTS 2026-12-08), drawn from repo files | A new dated document in `product/meetings/team-bi-weekly/docs/`, following the earlier bi-weekly reviews there, drawn from repo files |
| Expected source | `product/workflows/bi-weekly-update/workflow-spec.md`, `.../reference/2026-02-11.md` (canonical good output) | `product/meetings/team-bi-weekly/docs/` |

Paths in tasks 2 to 7 are relative to `product-development/`.
