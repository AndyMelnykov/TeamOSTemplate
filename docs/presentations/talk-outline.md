# AI-native product OS: version-controlled context that humans and agents both work from

**Speaker:** Andy Melnykov · [LinkedIn](https://www.linkedin.com/in/aamelnykov/)
**Repository:** <https://github.com/AndyMelnykov/TeamOSTemplate> (CC BY-NC 4.0)
**Slide deck (draft):** [product-os-overview-short.html](https://github.com/AndyMelnykov/TeamOSTemplate/blob/main/docs/presentations/product-os-overview-short.html)

---

## Logistics

| Item | Detail |
|---|---|
| **Format** | Talk plus live demo |
| **Length** | 30–45 minutes (slot to be confirmed): about 30 minutes of talk and demo, then Q&A |
| **Audience** | Product managers and engineers (primary). Designers and UX researchers (welcome) |
| **Prerequisites** | None. Knowing what a Git repo and a Markdown file are is enough. No coding required to follow the talk |
| **Speaker needs** | Screen share (HDMI or USB-C), an electrical outlet, an internet connection. The demo runs from the speaker's notebook |

---

## Abstract

Product knowledge lives in Notion, Slack, Jira and call recordings. People struggle to find it, new hires take weeks to piece it together, and AI agents can't navigate it at all. This talk presents the alternative I built and use with my own product team: a Git repository of structured, version-controlled context. It covers the whole product loop, from customer signals to hypotheses, validation, PRDs and the hand-off to engineering. PMs and agents work from the same files. This year it has run a team of 4 PMs across a portfolio of more than 35 products. I'll show how the repository is organized so agents find the right information without embeddings, where humans keep the decisions, and how the system stays consistent and improves with use. Then I'll run the loop live on an example product from the open-source template, which attendees can start using right away.

---

## Key takeaways

1. **One shared place where people and agents find the current answer and act on it.**
   In an AI-native team, PMs and agents work from the same storage. Nobody hunts across Notion, Slack, Jira and call recordings. A new teammate or an agent gets the same answer as the person who has been on the team longest. Agents can do real work, such as drafting a PRD or summarizing a call, because they find relevant, current information instead of guessing.
   - _How it works:_ a Git repo of Markdown, YAML and CSV. Nested `CLAUDE.md` routers describe each folder. Predictable file names (`{feature}-prd.md`) make documents easy to locate. One join table (`feature-index.yaml`) connects each feature to its PRD, RFCs, tickets and experiments. A question like "Why are we building this feature, and has it shipped?" takes about five file reads, without embeddings.
2. **Agents do the legwork; PMs keep the decisions.**
   PMs hand off the tedious work, such as summarizing calls, collecting evidence and drafting PRDs, and still control what the team commits to. The rules are written down, so you know what an agent did on its own and what is waiting for your sign-off.
   - _How it works:_ four levels. Agents act autonomously when they read, search, summarize or draft. Draft PRDs and feature-request extractions need review. Edits to shared definitions, strategy and decision files need approval. Overwriting raw evidence and silently fixing inconsistencies are blocked.
3. **Knowledge the team can trust: honest, consistent and self-improving.**
   A shared knowledge base is only useful if people trust it. It stays _honest_ because every claim traces back to its raw evidence. It stays _consistent_ because each term, metric and status has one definition, so "Draft" means the same thing in every document and every agent answer. It is _self-improving_ because friction gets logged and fixed, so the system gets better with use instead of going stale like a wiki.
   - _How it works:_ raw transcripts are kept beside their summaries and never overwritten. One `reference/` folder holds every canonical definition. Integrity checks run daily and commit their report, so problems and their age show up in `git log`. Agents log what tripped them up in a friction log that the team works through.
4. **One PM's best practice becomes the whole team's practice.**
   When one PM finds a better way to process a customer call, frame a hypothesis or write a PRD, it becomes a command that every PM and every agent runs the same way. New PMs start at the team's best level instead of their own. Quality and speed rise together and stop depending on who is on the case.
   - _How it works:_ discovery to delivery runs as slash commands. `/customer-call` and `/log-signal` capture evidence, `/hypothesis` turns signals into a testable bet, `/prd` writes against one canonical template, and the hand-off creates tickets. Each step leaves a file and a git diff to review. Agents log the recipes people still do by hand, and those become the next shared commands.

---

## Agenda

| Minutes | Block |
|---|---|
| 3 | The problem: product knowledge scattered across tools |
| 5 | The product loop as a repository: signals → hypotheses → validation → PRD → hand-off → measurement |
| 5 | How people and agents find information: routers, naming conventions, one join table |
| 3 | The human-agent boundary |
| 8–10 | Live demo: answering a product question, tracing it to evidence, adding a customer call to the loop |
| 3 | Trust and shared practice: integrity checks, friction logs, commands as team practice |
| 2 | What to do on Monday morning |
| 5–10 | Q&A |

---

## What attendees can do on Monday morning

Pick one product area. Add a `CLAUDE.md` that says what's in it, create one `feature-index.yaml` entry for your most-asked-about feature, then point an agent at it and ask a question you'd normally answer by pinging someone on Slack. If the agent gets it right in a few file reads, you've started.

---

## Speaker bio

### Short (about 50 words)

> Andy Melnykov is a product leader who builds and scales B2B SaaS and enterprise platforms, from 0→1 launches to eight-figure ARR businesses. Andy's AI work ranges from medical-imaging ML to today's agentic systems. This year Andy ran a team of 4 PMs across more than 35 products on the AI-native Product OS featured in this talk, and open-sourced it.

### Standard (about 85 words)

> Andy Melnykov is a product leader who builds and scales B2B SaaS and enterprise platforms, from 0→1 launches to eight-figure ARR businesses, and has run product and engineering organizations of up to 130 people. Andy's AI work has moved from production ML in medical imaging, through GenAI in SaaS workflows, to today's agentic products. This year Andy ran a team of 4 PMs across a portfolio of more than 35 products on the AI-native Product OS featured in this talk, and open-sourced the approach so other teams can use it.

---

## Licence

The repository is licensed [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): free to share and adapt with attribution, not for commercial use. Adoption guides for a new product and for an existing one are in the repository's `docs/` folder.
