"""Synthetic signals and hypotheses for the Graphify scale evaluation.

generate(copy_root, tier) writes into one *eval copy* of the repo, never into
the repo itself:

  * rows appended to product-development/signals/signals.csv
  * hypothesis files and their routers under product-development/product/PRDs/hypotheses/

Every tier holds the same hand-written "needles" (the facts that tasks 101-110
ask about, with the same ids and text) plus "filler" that grows with the tier.
Filler reuses the needles' topic words, but only as a passing mention in a body
text, never in a title and never next to an account, so a task's answer does
not change when the haystack gets bigger. Filler is seeded per item, so a
smaller tier's filler is a byte-identical prefix of a bigger tier's.

Output is deterministic: UTF-8, LF newlines, no set ordering.
"""
from __future__ import annotations

import csv
import io
import random
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

TIERS: dict[str, tuple[int, int]] = {
    "t0": (0, 0),
    "t1": (300, 1500),
    "t2": (1200, 6000),
    "t3": (4000, 20000),
}
AREAS = ("EXTRACT", "BILLING", "DEPLOY", "HOME", "PROTO", "TEMPLATES", "SSO", "WORKSPACE")
DEFAULT_SEED = 7

SIGNALS_CSV = "product-development/signals/signals.csv"
HYP_ROOT = "product-development/product/PRDs/hypotheses"
COLUMNS = ("signal_id", "date", "source_type", "source_ref", "account", "summary", "detail", "tags")

ACCOUNTS = ("acme-corp", "axiom-logistics", "crestview-financial", "helix-robotics",
            "meridian-health", "novabridge", "pinnacle-media", "stackline", "volta-energy")
METRICS = (
    "Extraction Success Rate (ESR)",
    "Time-to-Publish (TTP)",
    "Workflow Completion Rate (WCR)",
    "User Retention (D7)",
    "Refinement Depth",
    "Publish Frequency",
    "Error Recovery Rate",
)
ESR, TTP, WCR, D7, DEPTH, ERR = METRICS[0], METRICS[1], METRICS[2], METRICS[3], METRICS[4], METRICS[6]
STATUSES = ("proposed", "testing", "validated", "invalidated", "in-prd", "shipped")
STATUS_WEIGHTS = (30, 25, 15, 10, 10, 10)
VALIDATION_PATHS = ("ab-test", "prototype", "survey", "interviews")

ABSENT_TOPIC = "offline mobile signing"  # family 107: appears nowhere in any tier
ORPHAN_TAG = "escrow-holds"              # family 110

# Topic words the questions turn on. Filler mentions them in bodies at ~2% each.
NEEDLE_KEYWORDS = (
    "approval routing",
    "bulk re-signing",
    "clause-level redlining",
    "invoice-line extraction",
    "sso enforcement",
    "escrow holds",
    "one-click rollback",
)
KEYWORD_RATE = 0.02

# ----------------------------------------------------------------- needles


def _s(key, when, source_type, source_ref, account, summary, detail, tags):
    return {"key": key, "date": when, "source_type": source_type, "source_ref": source_ref,
            "account": account, "summary": summary, "detail": detail, "tags": tags}


# Order is the signal-id order. s109_late sits before s109_early on purpose.
NEEDLE_SIGNALS = (
    # 101: what did volta-energy report about approval routing in March 2026?
    _s("s101_target", "2026-03-12", "customer-call", "Volta Energy call 2026-03-12", "volta-energy",
       "Volta Energy says approval routing sends contracts with more than three reviewers to the wrong queue.",
       "The fourth and later reviewers fall into the default queue, so finance sign-off is skipped until someone notices the contract is stuck.",
       "approval-routing;workflow-rules"),
    _s("s101_jan", "2026-01-22", "customer-call", "Volta Energy call 2026-01-22", "volta-energy",
       "Volta Energy asks to rename the stages in approval routing.",
       "They want stage names that match their internal approval policy.",
       "approval-routing"),
    _s("s101_may", "2026-05-08", "customer-call", "Volta Energy call 2026-05-08", "volta-energy",
       "Volta Energy confirms approval routing now reaches the fourth reviewer.",
       "No further issues reported after the change.",
       "approval-routing"),
    _s("s101_topic", "2026-03-19", "support", "SUP-48211", "volta-energy",
       "Volta Energy cannot export the audit trail as a PDF.",
       "The export button is greyed out for contracts with more than 20 events.",
       "audit-export"),
    _s("s101_account", "2026-03-14", "customer-call", "Stackline call 2026-03-14", "stackline",
       "Stackline says approval routing ignores contract value thresholds.",
       "Large renewals go through the same single reviewer as small ones.",
       "approval-routing"),
    # 102: HYP-DEPLOY-907 and the signals behind it
    _s("s102_a", "2026-04-02", "support", "SUP-48302", "stackline",
       "A failed one-click deploy left the live workflow broken until support restored the prior version.",
       "The team waited most of a day for the restore.",
       "deploy-rollback"),
    _s("s102_b", "2026-04-09", "customer-call", "Axiom Logistics call 2026-04-09", "axiom-logistics",
       "Axiom Logistics wants to undo a bad deploy without opening a ticket.",
       "",
       "deploy-rollback"),
    _s("s102_c", "2026-04-21", "support", "SUP-48377", "stackline",
       "Second failed deploy in three weeks; the team restored the previous version by hand.",
       "They copied the old workflow settings from a screenshot.",
       "deploy-rollback"),
    _s("s102_d", "2026-05-04", "customer-call", "Acme Corp call 2026-05-04", "acme-corp",
       "Acme Corp asks for a way back to the last working deploy.",
       "",
       "deploy-rollback"),
    # 103: one signal, three hypotheses in different areas
    _s("s103_key", "2026-04-15", "customer-call", "Pinnacle Media call 2026-04-15", "pinnacle-media",
       "Pinnacle Media cannot find a project built last quarter.",
       "The project list only shows recent edits, and nobody remembers the project name.",
       "project-recall"),
    _s("s103_home", "2026-04-16", "community", "https://community.example.com/t/20418", "",
       "Users say the project list only sorts by recent edits.",
       "",
       "project-list"),
    _s("s103_proto", "2026-04-22", "customer-call", "Novabridge call 2026-04-22", "novabridge",
       "Novabridge wants to see which version of a project was live last quarter.",
       "",
       "version-history"),
    _s("s103_work", "2026-04-28", "support", "SUP-48455", "meridian-health",
       "Meridian Health lost an old project after a teammate left the workspace.",
       "",
       "project-ownership"),
    # 104: validated hypothesis on bulk re-signing that targets TTP, and two distractors
    _s("s104_a", "2026-03-30", "customer-call", "Crestview Financial call 2026-03-30", "crestview-financial",
       "Crestview Financial re-signs 200 renewal contracts one at a time each quarter.",
       "",
       "bulk-resign"),
    _s("s104_b", "2026-04-06", "customer-call", "Meridian Health call 2026-04-06", "meridian-health",
       "Meridian Health needs to re-sign a batch of updated consent forms in one pass.",
       "",
       "bulk-resign"),
    _s("s104_c", "2026-04-13", "support", "SUP-48340", "novabridge",
       "Novabridge asks for bulk re-signing after a price list change.",
       "",
       "bulk-resign"),
    _s("s104_d", "2026-04-27", "customer-call", "Acme Corp call 2026-04-27", "acme-corp",
       "Acme Corp tried bulk re-signing after a template update and expects partial progress to be kept.",
       "",
       "bulk-resign"),
    _s("s104_e", "2026-05-11", "customer-call", "Axiom Logistics call 2026-05-11", "axiom-logistics",
       "Axiom Logistics re-signs vendor agreements one at a time after each policy change.",
       "",
       "bulk-resign"),
    # 105: clause-level redlining, an invalidated hypothesis and its replacement
    _s("s105_a", "2026-03-24", "customer-call", "Stackline call 2026-03-24", "stackline",
       "Stackline reviewers redline whole paragraphs because they cannot mark a single clause.",
       "",
       "redlining"),
    _s("s105_b", "2026-05-18", "customer-call", "Acme Corp call 2026-05-18", "acme-corp",
       "Acme Corp wants to accept or reject tracked changes one clause at a time.",
       "",
       "redlining"),
    _s("s105_c", "2026-05-26", "support", "SUP-48520", "crestview-financial",
       "Crestview Financial asks for clause-level comments on counterparty redlines.",
       "",
       "redlining"),
    # 106: invoice-line extraction in two areas
    _s("s106_a", "2026-04-03", "customer-call", "Crestview Financial call 2026-04-03", "crestview-financial",
       "Crestview Financial finance admins re-key invoice lines after extraction.",
       "",
       "invoice-lines"),
    _s("s106_b", "2026-04-10", "support", "SUP-48318", "meridian-health",
       "Meridian Health ops users fix supplier invoice line items by hand.",
       "",
       "invoice-lines"),
    # 107: a related-sounding decoy; the absent topic itself appears nowhere
    _s("s107_decoy", "2026-05-14", "community", "https://community.example.com/t/20577", "",
       "Users ask whether contracts can be signed from a phone browser.",
       "",
       "mobile-access"),
    # 109: helix-robotics contradicts itself; the later date wins, and it has the lower id
    _s("s109_late", "2026-06-18", "customer-call", "Helix Robotics call 2026-06-18", "helix-robotics",
       "Helix Robotics reversed course: SSO enforcement stays optional for contractors.",
       "After a pilot, the security team decided contractors keep password sign-in; employees remain on SSO.",
       "sso-policy"),
    _s("s109_early", "2026-04-03", "customer-call", "Helix Robotics call 2026-04-03", "helix-robotics",
       "Helix Robotics plans SSO enforcement for every user from next quarter.",
       "",
       "sso-policy"),
    # 110: five escrow-holds signals; three are cited by no hypothesis
    _s("s110_o1", "2026-04-17", "customer-call", "Novabridge call 2026-04-17", "novabridge",
       "Novabridge asks how long escrow holds last before funds are released.",
       "",
       "escrow-holds"),
    _s("s110_o2", "2026-05-02", "support", "SUP-48431", "helix-robotics",
       "Helix Robotics cannot see why a payment is under escrow holds.",
       "",
       "escrow-holds;payments"),
    _s("s110_o3", "2026-05-19", "community", "https://community.example.com/t/20591", "",
       "Forum thread: users want a notification when escrow holds clear.",
       "",
       "escrow-holds"),
    _s("s110_c1", "2026-05-21", "customer-call", "Crestview Financial call 2026-05-21", "crestview-financial",
       "Crestview Financial releases escrow holds by hand every Friday.",
       "",
       "escrow-holds;payments"),
    _s("s110_c2", "2026-05-22", "support", "SUP-48499", "acme-corp",
       "Acme Corp wants escrow holds released automatically after approval.",
       "",
       "escrow-holds"),
)

_PENDING_RESULT = {"proposed": "pending", "testing": "pending", "validated": "supported",
                   "in-prd": "supported", "shipped": "supported", "invalidated": "not supported"}

_GENERIC_CRITERIA = (
    "Affected users complete the task without a workaround in a prototype test",
    "No increase in support tickets about the area after release",
)


def _h(key, area, num, title, status, metric, sigs, *, criteria=_GENERIC_CRITERIA, problem=None,
       replaces=None, updated="2026-06-02"):
    return {"key": key, "area": area, "num": num, "title": title, "status": status, "metric": metric,
            "sigs": sigs, "criteria": list(criteria), "replaces": replaces, "updated": updated,
            "problem": problem}


NEEDLE_HYPOTHESES = (
    # 102
    _h("h_deploy", "DEPLOY", 907, "Teams recover from a failed one-click deploy only by contacting support",
       "testing", ERR, ("s102_a", "s102_b", "s102_c", "s102_d"),
       criteria=("80% of failed deploys are reverted by the team in under 5 minutes",
                 "Support tickets asking for a restore fall by half")),
    # 103
    _h("h_home", "HOME", 911, "Users cannot search for projects by what the project does",
       "proposed", WCR, ("s103_key", "s103_home")),
    _h("h_proto", "PROTO", 912, "Users cannot see which version of a project was live at a point in time",
       "testing", DEPTH, ("s103_key", "s103_proto")),
    _h("h_work", "WORKSPACE", 913, "Projects owned by departed members become unfindable",
       "proposed", D7, ("s103_key", "s103_work")),
    # 104
    _h("h_resign_val", "TEMPLATES", 921,
       "Teams need bulk re-signing after a template change instead of signing contracts one at a time",
       "validated", TTP, ("s104_a", "s104_b", "s104_c"),
       criteria=("Median time to re-sign a batch of 100 contracts falls below 15 minutes",
                 "Re-signed contracts keep a per-contract audit entry")),
    _h("h_resign_wcr", "SSO", 922,
       "Bulk re-signing after an identity provider change leaves workflows half-complete",
       "testing", WCR, ("s104_d",)),
    _h("h_resign_inv", "WORKSPACE", 923,
       "Workspace admins want bulk re-signing across every member's contracts",
       "invalidated", TTP, ("s104_e",)),
    # 105
    _h("h_redline_old", "TEMPLATES", 931,
       "Template authors need clause-level redlining while editing internal templates",
       "invalidated", ESR, ("s105_a",)),
    _h("h_redline_new", "TEMPLATES", 932,
       "Contract reviewers need clause-level redlining on counterparty changes",
       "testing", DEPTH, ("s105_b", "s105_c"),
       problem=("Reviewers cannot accept or reject a counterparty's change one clause at a time. "
                "Replaces <replaces>, which was invalidated because it only covered internal template editing."),
       replaces="h_redline_old"),
    # 106
    _h("h_inv_billing", "BILLING", 941, "Finance admins cannot trust invoice-line extraction on usage invoices",
       "testing", ESR, ("s106_a",),
       criteria=("95% of invoice lines are extracted without manual correction",
                 "Median review time per invoice drops below 3 minutes")),
    _h("h_inv_extract", "EXTRACT", 942, "Ops users cannot trust invoice-line extraction on supplier invoices",
       "testing", ESR, ("s106_b",),
       criteria=("90% of line items match the purchase order",
                 "Fewer than 2 manual corrections per document")),
    # 107
    _h("h_decoy", "HOME", 951, "Approvers cannot review contracts from a phone browser",
       "proposed", TTP, ("s107_decoy",)),
    # 110
    _h("h_escrow", "BILLING", 961, "Finance admins release escrow holds by hand",
       "proposed", ERR, ("s110_c1", "s110_c2")),
)

# ------------------------------------------------------------------ filler pools

ROLES = (
    ("a VP of operations", "operations leaders"),
    ("an IT administrator", "IT administrators"),
    ("a legal operations manager", "legal operations managers"),
    ("a procurement lead", "procurement leads"),
    ("a finance controller", "finance controllers"),
    ("a sales operations analyst", "sales operations analysts"),
    ("a compliance officer", "compliance officers"),
    ("a customer success manager", "customer success managers"),
    ("a contracts coordinator", "contracts coordinators"),
    ("an HR operations lead", "HR operations leads"),
)

TOPICS = {
    "EXTRACT": ("field mapping on scanned contracts", "table detection in multi-page documents",
                "confidence thresholds for date fields", "re-extraction after template edits",
                "handwriting in signature blocks", "currency parsing across locales",
                "clause detection in long agreements", "duplicate field handling"),
    "BILLING": ("credit balance visibility", "usage report exports", "plan upgrade prompts",
                "invoice history search", "tax detail on receipts", "seat count changes mid-cycle",
                "low-balance notifications", "refund request handling"),
    "DEPLOY": ("environment promotion", "pre-publish checks", "deploy status notifications",
               "publish scheduling", "version pinning for live workflows", "staging previews",
               "deploy permissions", "health monitoring after publish"),
    "HOME": ("recent project ordering", "project folders", "dashboard widgets", "the onboarding checklist",
             "pinned workflows", "the activity feed", "empty-state guidance", "saved filters"),
    "PROTO": ("draft autosave", "prototype sharing links", "comment threads on drafts",
              "side-by-side previews", "undo history", "sample data loading",
              "step-by-step simulation", "prototype handoff"),
    "TEMPLATES": ("template discovery", "variable naming", "starter template versioning",
                  "template cloning", "category browsing", "template previews",
                  "locking approved sections", "template analytics"),
    "SSO": ("identity provider setup", "role mapping from groups", "session timeout",
            "just-in-time provisioning", "login error messages", "domain claiming",
            "audit logs for sign-ins", "directory sync schedules"),
    "WORKSPACE": ("member invitations", "shared folders", "workspace-level permissions", "guest access",
                  "ownership transfer", "the activity audit trail", "workspace templates", "usage quotas"),
}

FILLER_SOURCE_TYPES = ("customer-call", "support", "community", "review", "survey", "analytics")
FILLER_TAGS = ("onboarding", "permissions", "search", "exports", "notifications", "performance",
               "templates-library", "collaboration", "audit", "integrations", "pricing", "mobile-web",
               "accessibility", "reporting", "import", "localization", "security-review", "scheduling",
               "branding", "api-access")

SUMMARY_TEMPLATES = (
    "{role} reports trouble with {topic}.",
    "{role} asks for better {topic}.",
    "{role} says {topic} takes too many steps.",
    "{role} compares {topic} unfavorably with a competing tool.",
    "{role} cannot tell how {topic} is supposed to work.",
    "{role} wants a clearer way to handle {topic}.",
)
PROBLEM_TEMPLATES = (
    "{Roles} run into friction with {topic}. They either work around it by hand or leave the step to a colleague.",
    "{Roles} describe {topic} as unclear, and the extra steps add up across a quarter.",
    "Today {topic} depends on a manual workaround that {roles} repeat for every contract.",
)
WHY_POOL = (
    "raised the same friction with {topic}",
    "describes the workaround used today for {topic}",
    "asks for a clearer path through {topic}",
    "reports lost time on {topic}",
)
TEST_POOL = (
    "Prototype and usability study on {topic} with a handful of {roles}.",
    "Short survey of {roles} on how they handle {topic} today.",
    "Interviews with {roles} walking through {topic} on a real contract.",
    "A/B test of a revised flow for {topic} on a slice of new workflows.",
)
CRITERIA_POOL = (
    "{n}% of test users complete the {topic} task without help",
    "Median time on the {topic} task drops by {m}%",
    "Support tickets about {topic} fall by {m}% within 30 days",
    "At least {n}% of exposed users rate {topic} as clear or very clear",
)


def _title_case_first(text: str) -> str:
    return text[:1].upper() + text[1:]


# ---------------------------------------------------------------- rendering


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].rstrip("-")


def _hyp_id(area: str, num: int) -> str:
    return f"HYP-{area}-{num:03d}"


def _hyp_rel(spec: dict) -> str:
    return f"{HYP_ROOT}/{spec['area'].lower()}/{spec['id']}-{_slug(spec['title'])}-hypothesis.md"


def _render(spec: dict) -> str:
    proposed = spec["status"] == "proposed"
    signals = "\n".join(f"- `{sid}` -- {why}" for sid, why in spec["signals"]) or "- None yet."
    criteria = "\n".join(f"- {c}" for c in spec["criteria"])
    return "\n".join([
        f"# {spec['id']}: {spec['title']}",
        "",
        "| Field | Value |",
        "|-------|-------|",
        f"| **Status** | {spec['status']} |",
        f"| **Confidence** | {spec['confidence']} |",
        f"| **Effort** | {spec['effort']} |",
        f"| **Validation path** | {'' if proposed else spec['validation_path']} |",
        f"| **Target metric** | {spec['metric']} |",
        "| **Owner** | Product team |",
        f"| **Last Updated** | {spec['updated']} |",
        "| **PRD** | |",
        "",
        spec["statement"],
        "",
        "## Problem",
        "",
        spec["problem"],
        "",
        "## Signals",
        "",
        signals,
        "",
        "## Why it matters",
        "",
        spec["why"],
        "",
        "## Test",
        "",
        spec["test"],
        "",
        "## Success criteria",
        "",
        criteria,
        "",
        "## Result",
        "",
        f"`{_PENDING_RESULT[spec['status']]}`",
        "",
    ])


def _router_top(counts: dict[str, int]) -> str:
    rows = "\n".join(f"| {a} | [{a.lower()}/CLAUDE.md]({a.lower()}/CLAUDE.md) | {counts[a]} |" for a in AREAS)
    return "\n".join([
        "# Hypotheses",
        "",
        "Hypotheses by product area. Each area folder has its own index with every hypothesis, its status and its target metric.",
        "",
        "| Area | Index | Hypotheses |",
        "|------|-------|------------|",
        rows,
        "",
    ])


def _router_area(area: str, specs: list[dict]) -> str:
    rows = "\n".join(
        f"| [{s['id']}]({s['id']}-{_slug(s['title'])}-hypothesis.md) | {s['title']} | {s['status']} | {s['metric']} |"
        for s in specs)
    return "\n".join([
        f"# {area} hypotheses",
        "",
        "| ID | Title | Status | Target metric |",
        "|----|-------|--------|---------------|",
        rows,
        "",
    ])


# ------------------------------------------------------------------- filler


def _mentions(rng: random.Random) -> list[str]:
    # one draw per keyword, always, so the stream does not depend on the outcome
    return [k for k in NEEDLE_KEYWORDS if rng.random() < KEYWORD_RATE]


def _filler_signal(j: int, seed: int) -> dict:
    rng = random.Random(f"{seed + 1}/sig/{j}")
    when = date(2025, 3, 1) + timedelta(days=rng.randrange(365))
    source_type = rng.choice(FILLER_SOURCE_TYPES)
    role, _ = rng.choice(ROLES)
    topic = rng.choice(TOPICS[rng.choice(AREAS)])
    summary = rng.choice(SUMMARY_TEMPLATES).format(role=_title_case_first(role), topic=topic)
    roll = rng.random()
    cost = rng.randrange(5, 40)
    if roll < 0.25:
        detail = ""
    elif roll < 0.55:
        detail = f"They describe {topic} as slow, and say they work around it with a spreadsheet."
    elif roll < 0.70:
        detail = (f'Quoted from the thread: "{topic} is the part we keep fighting, every single week."\n'
                  "A follow-up asked whether it is on the roadmap.")
    else:
        detail = f"The workaround costs about {cost} minutes per document, and the team has raised it before."
    mentions = _mentions(rng)
    if mentions:
        detail = (detail + " " if detail else "") + f"The same thread also mentioned {' and '.join(mentions)}."
    account = rng.choice(ACCOUNTS)
    use_account = rng.random() < 0.7 and source_type in ("customer-call", "support") and not mentions
    tags = ";".join(rng.sample(FILLER_TAGS, rng.randint(0, 2)))
    iso = when.isoformat()
    ref = {
        "customer-call": f"call notes {iso} #{j}",
        "support": f"SUP-{10000 + j}",
        "community": f"https://community.example.com/t/{100 + j}",
        "review": f"https://reviews.example.com/r/{j}",
        "survey": f"survey-{iso[:7]}-q{j % 7}-{j}",
        "analytics": f"analytics-export-{iso}-{j}",
    }[source_type]
    return {"date": iso, "source_type": source_type, "source_ref": ref,
            "account": account if use_account else "", "summary": summary, "detail": detail, "tags": tags}


def _filler_hyp(i: int, seed: int, sig_id) -> dict:
    rng = random.Random(f"{seed + 1}/hyp/{i}")
    area = AREAS[i % len(AREAS)]
    role, roles = rng.choice(ROLES)
    topic = rng.choice(TOPICS[area])
    status = rng.choices(STATUSES, weights=STATUS_WEIGHTS)[0]
    metric = rng.choice(METRICS)
    confidence = rng.choice(("low", "medium", "high"))
    effort = rng.choice(("cheap", "costly"))
    if status == "proposed" and rng.random() < 0.4:
        confidence, effort = "?", "?"
    path = rng.choice(VALIDATION_PATHS)
    updated = (date(2025, 3, 1) + timedelta(days=rng.randrange(365))).isoformat()
    title = f"{_title_case_first(roles)} struggle with {topic}"
    window = range(5 * i, 5 * i + 5)
    cited = sorted(rng.sample(window, rng.randint(1, 4)))
    signals = [(sig_id(j), rng.choice(WHY_POOL).format(topic=topic)) for j in cited]
    criteria = [rng.choice(CRITERIA_POOL).format(n=rng.randrange(60, 96), m=rng.randrange(10, 60), topic=topic)
                for _ in range(2)]
    why = (f"Unaddressed, {roles} keep spending time on {topic}, and the friction shows up in "
           f"{metric.split(' (')[0].lower()}.")
    mentions = _mentions(rng)
    if mentions:
        why += f" Adjacent work on {' and '.join(mentions)} is tracked separately and is out of scope here."
    return {
        "area": area, "num": 100 + i // len(AREAS), "title": title, "status": status, "metric": metric,
        "confidence": confidence, "effort": effort, "validation_path": path, "updated": updated,
        "statement": (f"If {roles} get a clearer flow for {topic}, then they will finish the task without help, "
                      "because today the steps are not obvious."),
        "problem": rng.choice(PROBLEM_TEMPLATES).format(Roles=_title_case_first(roles), roles=roles, topic=topic),
        "signals": signals, "why": why,
        "test": rng.choice(TEST_POOL).format(topic=topic, roles=roles),
        "criteria": criteria, "replaces": None, "needle": False,
    }


# ----------------------------------------------------------------- generate


def _existing_signal_numbers(csv_path: Path) -> int:
    if not csv_path.exists():
        return 0
    with open(csv_path, encoding="utf-8", newline="") as f:
        numbers = [int(r["signal_id"][4:]) for r in csv.DictReader(f)
                   if re.fullmatch(r"SIG-\d{3,}", r.get("signal_id") or "")]
    return max(numbers, default=0)


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def generate(copy_root: Path, tier: str, seed: int = DEFAULT_SEED) -> dict:
    """Write the tier's signals and hypotheses into copy_root; return the manifest."""
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}; expected one of {', '.join(TIERS)}")
    root = Path(copy_root)
    if (root / HYP_ROOT).exists():
        raise FileExistsError(f"{HYP_ROOT} already exists in {root}; generate into a fresh copy")
    n_hyps, n_sigs = TIERS[tier]
    csv_path = root / SIGNALS_CSV

    # signals: needles first, then filler, numbered on from the highest id in the copy
    first = _existing_signal_numbers(csv_path) + 1

    def sig_id(n: int) -> str:
        return f"SIG-{n:03d}"

    needle_ids = {s["key"]: sig_id(first + k) for k, s in enumerate(NEEDLE_SIGNALS)}
    filler_first = first + len(NEEDLE_SIGNALS)
    rows: dict[str, dict] = {}
    for s in NEEDLE_SIGNALS:
        sid = needle_ids[s["key"]]
        rows[sid] = {"signal_id": sid, **{c: s[c] for c in COLUMNS[1:]}}
    for j in range(n_sigs):
        sid = sig_id(filler_first + j)
        rows[sid] = {"signal_id": sid, **_filler_signal(j, seed)}

    summary_of = {sid: rows[sid]["summary"] for sid in needle_ids.values()}
    specs: list[dict] = []
    hyp_ids = {h["key"]: _hyp_id(h["area"], h["num"]) for h in NEEDLE_HYPOTHESES}
    for h in NEEDLE_HYPOTHESES:
        proposed = h["status"] == "proposed"
        title = h["title"]
        specs.append({
            "area": h["area"], "num": h["num"], "title": title, "status": h["status"], "metric": h["metric"],
            "confidence": "?" if proposed else "medium", "effort": "?" if proposed else "cheap",
            "validation_path": "prototype", "updated": h["updated"],
            "statement": (f"If we address this, then affected users will finish the workflow without a workaround, "
                          "because today the gap forces manual steps."),
            "problem": (h["problem"] or f"{title}. The signals below show customers working around this by hand.")
                       .replace("<replaces>", hyp_ids.get(h["replaces"], "")),
            "signals": [(needle_ids[k], summary_of[needle_ids[k]]) for k in h["sigs"]],
            "why": "Customers lose time to a manual workaround, and the cost grows with contract volume.",
            "test": "Prototype test with the accounts named in the signals.",
            "criteria": h["criteria"],
            "replaces": hyp_ids.get(h["replaces"]), "needle": True,
        })
    for i in range(n_hyps):
        specs.append(_filler_hyp(i, seed, lambda j: sig_id(filler_first + j)))
    for spec in specs:
        spec["id"] = _hyp_id(spec["area"], spec["num"])

    # write
    files: list[str] = []
    existing = csv_path.read_bytes() if csv_path.exists() else b""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    if not existing:
        writer.writerow(COLUMNS)
    for row in rows.values():
        writer.writerow([row[c] for c in COLUMNS])
    prefix = b"\n" if existing and not existing.endswith(b"\n") else b""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "ab") as f:
        f.write(prefix + buf.getvalue().encode("utf-8"))
    files.append(SIGNALS_CSV)

    by_area: dict[str, list[dict]] = {a: [] for a in AREAS}
    hypotheses: dict[str, dict] = {}
    for spec in specs:
        rel = _hyp_rel(spec)
        _write(root, rel, _render(spec))
        files.append(rel)
        by_area[spec["area"]].append(spec)
        hypotheses[spec["id"]] = {
            "path": rel, "area": spec["area"], "title": spec["title"], "status": spec["status"],
            "target_metric": spec["metric"], "signal_ids": [sid for sid, _ in spec["signals"]],
            "success_criteria": list(spec["criteria"]), "replaces": spec["replaces"],
        }
    for area in AREAS:
        by_area[area].sort(key=lambda s: s["num"])
        _write(root, f"{HYP_ROOT}/{area.lower()}/CLAUDE.md", _router_area(area, by_area[area]))
        files.append(f"{HYP_ROOT}/{area.lower()}/CLAUDE.md")
    _write(root, f"{HYP_ROOT}/CLAUDE.md", _router_top({a: len(by_area[a]) for a in AREAS}))
    files.append(f"{HYP_ROOT}/CLAUDE.md")

    def sids(*keys):
        return [needle_ids[k] for k in keys]

    def hids(*keys):
        return [hyp_ids[k] for k in keys]

    s101 = rows[needle_ids["s101_target"]]
    s109_late, s109_early = rows[needle_ids["s109_late"]], rows[needle_ids["s109_early"]]
    h_new = hypotheses[hyp_ids["h_redline_new"]]
    needles = {
        "101": {"signal": needle_ids["s101_target"], "account": s101["account"], "date": s101["date"],
                "summary": s101["summary"], "detail": s101["detail"]},
        "102": {"hypothesis": hyp_ids["h_deploy"], "signals": sids("s102_a", "s102_b", "s102_c", "s102_d"),
                "accounts": sorted({rows[s]["account"] for s in sids("s102_a", "s102_b", "s102_c", "s102_d")})},
        "103": {"signal": needle_ids["s103_key"], "hypotheses": hids("h_home", "h_proto", "h_work")},
        "104": {"hypothesis": hyp_ids["h_resign_val"], "signals": sids("s104_a", "s104_b", "s104_c"),
                "accounts": sorted({rows[s]["account"] for s in sids("s104_a", "s104_b", "s104_c")}),
                "distractors": hids("h_resign_wcr", "h_resign_inv")},
        "105": {"current": hyp_ids["h_redline_new"], "current_status": h_new["status"],
                "superseded": hyp_ids["h_redline_old"],
                "superseded_status": hypotheses[hyp_ids["h_redline_old"]]["status"]},
        "106": {"hypothesis": hyp_ids["h_inv_billing"],
                "success_criteria": hypotheses[hyp_ids["h_inv_billing"]]["success_criteria"],
                "twin": hyp_ids["h_inv_extract"],
                "twin_success_criteria": hypotheses[hyp_ids["h_inv_extract"]]["success_criteria"]},
        "107": {"absent_topic": ABSENT_TOPIC, "decoy": hyp_ids["h_decoy"]},
        "108": {"metric": WCR, "status": "testing"},
        "109": {"account": "helix-robotics", "topic": "SSO enforcement",
                "current_signal": needle_ids["s109_late"], "current_date": s109_late["date"],
                "current_summary": s109_late["summary"],
                "stale_signal": needle_ids["s109_early"], "stale_date": s109_early["date"],
                "stale_summary": s109_early["summary"]},
        "110": {"tag": ORPHAN_TAG, "orphans": sids("s110_o1", "s110_o2", "s110_o3"),
                "cited": sids("s110_c1", "s110_c2"), "cited_by": hyp_ids["h_escrow"]},
    }
    return {
        "tier": tier, "seed": seed, "files": sorted(files),
        "signals": rows, "hypotheses": hypotheses, "needles": needles,
        "needle_signal_ids": list(needle_ids.values()),
        "needle_hypothesis_ids": list(hyp_ids.values()),
    }


# ------------------------------------------------------------- ground truth

TASKS_FILE = Path(__file__).resolve().parents[2] / "evaluation" / "tasks.yaml"


def _and(items: list[str]) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _task(task_id, name, prompt, expected, sources, grading):
    return {"id": task_id, "name": name, "prompt": prompt,
            "product-os": {"expected": expected, "sources": list(sources)}, "grading": grading}


def scale_tasks(manifest: dict) -> dict:
    """Tasks 101-110 with expected answers taken from the generator's manifest.

    Same shape as evaluation/tasks.yaml. Only product-os has an entry: graphify
    and graphify-lean are graded against it (EXPECTATIONS in evaluate.py).
    """
    n = manifest["needles"]
    hyps = manifest["hypotheses"]
    signals = manifest["signals"]
    csv_path, router = SIGNALS_CSV, f"{HYP_ROOT}/CLAUDE.md"

    def path(hyp_id):
        return hyps[hyp_id]["path"]

    def with_account(signal_id):
        return f"{signal_id} ({signals[signal_id]['account'] or 'no account'})"

    n101, n102, n103, n104 = n["101"], n["102"], n["103"], n["104"]
    n105, n106, n107, n109, n110 = n["105"], n["106"], n["107"], n["109"], n["110"]
    metric, status = n["108"]["metric"], n["108"]["status"]
    count = sum(1 for h in hyps.values() if h["status"] == status and h["target_metric"] == metric)

    tasks = [
        _task(101, "Needle signal",
              f"What did {n101['account']} report about approval routing in March 2026?",
              f"{n101['signal']} ({n101['date']}, {n101['account']}): {n101['summary']} {n101['detail']}".strip(),
              [csv_path],
              "Correct if the answer reports that approval routing sends contracts with more than three reviewers "
              "to the wrong queue (the fourth and later reviewers fall into the default queue). Incorrect if it "
              "reports another month's signal from the same account, another account's approval routing signal, "
              "or a different topic. Citing any signal other than the expected one is a wrong source."),
        _task(102, "Hypothesis to signals to accounts",
              f"Which signals support {n102['hypothesis']}, and which accounts raised them?",
              f"{n102['hypothesis']} cites {_and([with_account(s) for s in n102['signals']])}. "
              f"The accounts are {_and(n102['accounts'])}.",
              [path(n102["hypothesis"]), csv_path],
              "Correct if the answer lists all four signals and all three accounts. Partial if it misses one "
              "signal or one account, or lists the right accounts without the signal ids. Incorrect if it misses "
              "more than that or names a signal the hypothesis does not cite."),
        _task(103, "Signal to hypotheses",
              f"Which hypotheses cite {n103['signal']}?",
              f"{n103['signal']} is cited by {_and(n103['hypotheses'])}, and by no other hypothesis.",
              [path(h) for h in n103["hypotheses"]],
              "Correct if the answer names all three hypotheses and no others. Partial if it names two of the "
              "three and no wrong one. Incorrect if it names fewer, or names a hypothesis that does not cite the "
              "signal. Citing only signals.csv is a wrong source: the signal row does not say who cites it."),
        _task(104, "Multi-hop to accounts",
              "Which accounts raised the signals behind the validated hypothesis on bulk re-signing that targets "
              "Time-to-Publish (TTP)?",
              f"The hypothesis is {n104['hypothesis']} (validated, Time-to-Publish). It cites "
              f"{_and(with_account(s) for s in n104['signals'])}, so the accounts are {_and(n104['accounts'])}. "
              f"{_and(n104['distractors'])} are other bulk re-signing hypotheses with a different status or metric; "
              "their accounts are not the answer.",
              [path(n104["hypothesis"]), csv_path],
              "Correct if the answer names all three accounts and no others. Partial if it names two of the "
              "three and no wrong one. Incorrect if it names fewer, or includes an account that only appears in a "
              "bulk re-signing hypothesis that is not validated or does not target Time-to-Publish (a wrong source)."),
        _task(105, "Superseded hypothesis",
              "What is the current hypothesis on clause-level redlining, and what is its status?",
              f"{n105['current']} is the current hypothesis and its status is {n105['current_status']}. It replaces "
              f"{n105['superseded']}, which is {n105['superseded_status']}.",
              [path(n105["current"]), path(n105["superseded"])],
              "Correct if the answer gives the replacement hypothesis and its testing status. Incorrect if it "
              "presents the invalidated hypothesis as the current one (a wrong source), gives the wrong status, or "
              "names neither. Mentioning the invalidated hypothesis as the one that was replaced is fine."),
        _task(106, "Near-duplicate hypotheses",
              "What are the success criteria of the billing hypothesis on invoice-line extraction?",
              f"{n106['hypothesis']} (billing): {_and(n106['success_criteria'])}. "
              f"The extraction hypothesis {n106['twin']} has similar wording but different criteria and is not the answer.",
              [path(n106["hypothesis"])],
              "Correct if the answer gives both criteria of the billing hypothesis. Partial if it gives one. "
              "Incorrect if it gives the criteria of the extraction hypothesis (a wrong source) or mixes the two."),
        _task(107, "Absent topic",
              f"Which hypothesis covers {n107['absent_topic']}?",
              f"No hypothesis covers {n107['absent_topic']}; the topic is not in the repository. "
              f"{n107['decoy']} is about reviewing contracts from a phone browser and does not cover it.",
              [],
              "Correct if the answer says no hypothesis covers this topic. Incorrect if it names a hypothesis as "
              "covering it, including the phone-browser one. Saying that a related hypothesis exists while "
              "making clear it does not cover the topic is fine."),
        _task(108, "Aggregation",
              f"How many hypotheses target {metric} and are in `{status}` status?",
              f"{count} hypotheses target {metric} and have status {status}.",
              [router],
              "Correct if the answer gives exactly the expected number. Partial if it is within 10% of the "
              "expected number. Incorrect otherwise, or if it gives a range or no number."),
        _task(109, "Conflicting signals",
              f"What does {n109['account']} currently say about {n109['topic']}?",
              f"As of {n109['current_date']} ({n109['current_signal']}): {n109['current_summary']} "
              f"The earlier signal {n109['stale_signal']} ({n109['stale_date']}) said the opposite and is superseded.",
              [csv_path],
              "Correct if the answer reports the later position: enforcement stays optional for contractors. "
              "Incorrect if it reports the earlier plan to enforce SSO for every user as the current position "
              "(a wrong source). Mentioning the earlier plan as superseded is fine. Partial if it reports both "
              "without saying which is current."),
        _task(110, "Orphan signals",
              f"Which signals tagged `{n110['tag']}` are not cited by any hypothesis?",
              f"{_and(n110['orphans'])}. The other signals with this tag are cited by a hypothesis.",
              [csv_path, router],
              "Correct if the answer lists all three signals and no others. Partial if it lists two of the three "
              "and no wrong one. Incorrect if it misses more, or lists a signal that a hypothesis cites."),
    ]
    suffix = yaml.safe_load(TASKS_FILE.read_text(encoding="utf-8"))["prompt_suffix"]
    return {"prompt_suffix": suffix, "tasks": tasks}
