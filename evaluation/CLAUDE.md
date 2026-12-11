# Evaluation

A small benchmark measuring whether this repo's context architecture helps an agent answer real product questions, compared with the same content kept the traditional way (no routers, indexes or reference layer) and with Product OS plus a generated knowledge graph (Graphify). Run it with `scripts/evaluation/evaluate.py`.

## Doc Index

| File | Description |
|------|--------------|
| `task-set.md` | Seven grounded tasks, each with a verifiable expected answer and source per condition |
| `tasks.yaml` | Machine-readable task set: prompts, per-condition expected answers, judge grading rules |
| `protocol.md` | Product OS vs. Graphify vs. traditional-repo method: conditions, isolation, LLM judge, metrics, commands |
| `skill-acceptance-protocol.md` | Paired before/after check for a *specific* new skill or reference doc — narrower than `protocol.md`, run before merging any addition |
| `papercuts-task-set.md` | Behavioral eval for the `papercuts` skill — positive cases where friction should be logged, negative cases where it shouldn't |
| `project-retro-task-set.md` | Scenario eval for the `project-retro` skill — findings it must and must not report on synthetic sessions |
| `results/` | Dated run outputs: one summary `.md` per run, plus a folder with per-run rows and graded answers |
