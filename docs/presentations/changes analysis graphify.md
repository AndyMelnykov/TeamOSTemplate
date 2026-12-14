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

