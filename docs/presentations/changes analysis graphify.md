## Why the Graphify agent cost more

First, a correction to the premise: Graphify didn't give better results. 98% vs. 95% comes down to one run on one task (20 vs. 19 fully correct out of 21), which is normal run-to-run variation. So there was no gain that could have made it faster.

The transcripts show where the extra tokens come from. These are medians over tasks 1–6:

| | Product OS | Graphify |
|---|---|---|
| Context sent on the first call, before any work | 8.7k tokens | 14.8k tokens |
| Model calls per answer | 3 | 4 |
| Total context tokens | 43k | 77k |
| Size of what the tools and the graph returned | 14.3k chars | 15.9k chars (graph: 1.3k) |

**1. A fixed tax on every call (about 70% of the gap).** Each model call re-sends the whole conversation. The Graphify setup adds about 6k tokens to every call: the definitions of its nine graph tools, the shell tool, and Graphify's always-on instructions. Over 4 calls that's about 24k of the 34k difference.

**2. The graph added a step instead of replacing one (the other 30%).** With Product OS, agents go search → read the file. With Graphify, they go query the graph → search → read the file. The graph returns a map ("node X, defined in file Y"), not the answer text, so the agent still has to open the file. The repo's Doc Index already gets agents to the right file in one or two steps, so there was nothing for the graph to shorten.

**3. On the long task, shell detours doubled the round trips.** On task 7 (the bi-weekly update), both setups ended up reading the same material: about 210k characters of tool output each. Graphify took 32 calls to do it instead of 17, because it went through the shell and some commands were refused and retried. Each extra call re-sends a context that has grown past 100k tokens, so the total more than doubles (2.7M vs. 1.1M).

**Why dollars rose less than tokens (+19% vs. +79%):** most of the re-sent context is cached, and cached tokens cost about a tenth of the normal input price.

So the cost comes from how the tool is wired in, not from the graph itself. The useful question for scale: once search gets noisy, does the graph save enough steps to pay back the fixed ~6k-token tax on every call?

## Checking whether this holds at scale

Yes, you need more content and more tasks, generated so that the right answers are known in advance. The current benchmark has three limits:

1. **The repo is small.** At about 480 files, search is cheap and precise, which is the best case for plain folders and the worst case for a graph.
2. **Only one of the 7 tasks separates the setups.** The other six test nothing about structure.
3. **Too few runs for accuracy.** 21 runs per setup can only detect differences of about 15 points or more. Proving a 5-point difference would take hundreds of runs. Token and time differences are much more stable and show up with far fewer runs.

What I'd do:

- **Grow the content in steps and measure at each size.** Generate more products with the same artifact types (PRDs, RFCs, call summaries, experiments, signals, tickets) at roughly 1×, 5× and 20× the current size, and run all three setups at each size. That gives a curve showing where each setup starts to break down, rather than a single data point.
- **Add the noise that real repos have.** Near-duplicate feature names across products, an outdated PRD next to its replacement, conflicting metric definitions, and many calls mentioning similar requests. This is where search finds the wrong file, and it's what the "wrong-source" metric is meant to catch (it never triggered in either run).
- **Write ground truth while generating the content.** If the generator plants "feature X has these 9 artifacts" or "customer Y asked for Z in call 3", the expected answers are correct by construction. That avoids the hand-written grading-rule errors that cost us a re-grade in both runs.
- **Write more of the tasks that discriminate,** 20–30 of them:
  - "find everything about X"
  - multi-step questions ("which customers asked for the feature that experiment Y tested?")
  - "is this still current?" traps
  - questions whose correct answer is "that doesn't exist"
- **Watch where each setup's costs come from as it grows.**
  - Product OS: `feature-index.yaml` grows with every feature. At 35 products, reading it may cost more than it saves, unless it's split per product area.
  - Graphify: the ~6k tax per call stays flat, but each graph rebuild costs about 2M tokens per 300 files.
- **Retest Graphify with only its graph tools** (no shell, no hooks), so the result measures the graph and not the wiring.


## Scale result (t0 and t1)

**Status: partial.** Two of the four tiers ran. t2 was started and stopped part-way through the graph build, because the run used up the 5-hour plan limit and could not finish. t3 was never started. Everything below holds for repos up to about 860 documents (t1: 313 generated hypotheses and 1,560 generated signals on top of the original repo). Nothing is known about larger sizes.

Setup as planned: 10 tasks (IDs 101–110) × 3 conditions × 3 reps = 90 runs per tier, Sonnet 5.5 at effort `high`, Opus 5.5 as judge. Medians over 30 runs per condition. Raw data: `evaluation/results/2026-12-17-scale-t0/`, `…-t1/`, and the cross-tier tables in `evaluation/results/2026-12-18-scale.md`.

| | t0 | t1 |
|---|---|---|
| Accuracy: Product OS / Graphify / graph tools only | 100% / 100% / 100% | 100% / 100% / 100% |
| Accuracy on multi-hop families 102/103/104/110 | 100% in all three | 100% in all three |
| Wrong-source rate | 0% in all three | 0% in all three |
| Context tokens, Product OS | 55.1k | 61.5k (+12%) |
| Context tokens, Graphify | 82.1k (+49% vs. Product OS) | 89.0k (+45%) |
| Context tokens, graph tools only | 62.7k (+14%) | 97.8k (+59%) |
| Time to answer, Product OS / Graphify / graph tools only | 17 / 23 / 20 s | 19 / 26 / 24 s |
| Runs that called the graph at all: Graphify / graph tools only | 14 of 30 / 1 of 30 | 20 of 30 / 1 of 30 |
| Graph build (tokens in + out; wall time) | 4.35M; 58 min | 1.18M more (two attempts); 32 min more |

### What this says

1. **Graphify did not break even on tokens at either size, and it gave no accuracy gain.** Every arm scored 100% at both tiers, including the multi-hop, orphan and "is this still current?" tasks that the scale run was built to stress. Product OS's context cost grew only 12% while the content grew about 3× in documents. The gap to Graphify stayed roughly constant (+27k tokens at t0, +27k at t1), which looks like a fixed per-query cost, not a cost that shrinks as the haystack grows.
2. **Break-even is "never" at both sizes.** The plan measures it with the graph-tools-only arm. That arm used 7.6k more tokens per query than Product OS at t0 and 36.3k more at t1, so there is no per-query saving to pay the build back. The build cost 5.5M tokens in total (4.35M at t0 plus 1.18M more at t1; the t1 build was incremental thanks to the cache).
3. **The "tax comes from the wiring" explanation is not confirmed.** The graph-tools-only arm (no Bash, no hooks, no always-on instructions) was cheaper than Graphify at t0 (+14% vs. +49%) but costlier at t1 (+59% vs. +45%). More importantly, it called the graph in only 1 run out of 30 at each tier. Without the hooks and instructions, the agent never reached for the graph, so that arm mostly measures "nine extra tool definitions that go unused", not "the graph used without the wiring". Its jump at t1 is therefore not explained by graph use; with 3 reps per task I would not read more into it than "noisy, and not better".
4. **When Graphify's own wiring did lead agents to the graph, it did not make them faster overall.** Graph-using runs had a lower median than the rest (75k vs. 82k at t0, 81k vs. 97k at t1), but the agent chose when to use it, so that is selection (it likely used the graph on questions that were easier anyway), not a measured saving. Graph use also brought wasted calls: 3 refused shell commands at t0 and 14 at t1 (in 8 of 30 runs), because Bash is allowed only for `graphify …`.
5. **Product OS's routers did well.** The generated per-area index tables kept searching cheap (4 search calls and 2 files opened, median, at both sizes). The concern in the spec, that the index grows with the content until reading it costs more than it saves, did not show up by t1. One caveat in the other direction: the generated indexes are complete and correct by construction, which a hand-kept index would not be.

### Limits of this result

- **Accuracy is at its ceiling.** 100% everywhere means these tasks cannot separate the arms on accuracy at these sizes. A real difference would show up only with harder tasks or bigger tiers.
- **Synthetic content.** The filler reuses the needles' vocabulary at a fixed rate, but it is still generated text: more uniform than real notes and with no real cross-references.
- **Medians over 30 runs per condition,** with 3 reps per task. Token and time gaps of this size are stable; the t1 difference between Graphify and the graph-tools-only arm (89k vs. 98k) is not.
- **Graph build reliability.** At t1 the first build silently dropped 7 of 9 extraction chunks (229 of 313 hypothesis files had no node). The harness guard caught it, and a re-run from the cache finished the job. A team using Graphify at this size should check for the same thing.
- **Stopping rule.** It is defined for t2. Its token condition was already met at t1 (the graph-tools-only arm used more tokens than Product OS), and accuracy gave no sign of an advantage on multi-hop families, so t3 would most likely have been skipped.

### Answer to the plan's three questions

- *Where does Graphify break even on tokens or win on accuracy?* Not at any size tested (up to t1). Whether it does at a few thousand documents is untested.
- *Does graph-tools-only vs. Graphify confirm the tax is the wiring?* Not confirmed (point 3).
- *Build cost amortised over queries?* Never, since there is no per-query saving; the build was 5.5M tokens.
