"""Deterministic rules that run BEFORE any model call.

Cheap, explainable and testable: the model is only asked about jobs that pass
these rules, which keeps cost down and keeps hard requirements out of the
model's hands.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Job

ACTIVE_CLEARANCE = re.compile(
    r"(active|current)\s+(u\.?s\.?\s+)?(government\s+)?(secret|top secret|ts/sci|ts)\b"
    r"|(secret|ts/sci|top secret)\s+clearance\s+(is\s+)?required"
    r"|full[- ]scope poly",
    re.I,
)
ELIGIBILITY_ONLY = re.compile(r"(eligib\w*|ability) (for|to obtain)", re.I)
MONEY = re.compile(r"\$\s?(\d{2,3})(?:,(\d{3})|k|K)")


@dataclass
class Rules:
    title_include: list[str] = field(default_factory=lambda: [
        "forward deployed", "deployed engineer", "deployment strategist",
        "applied ai", "ai solutions", "ai engineer", "solutions architect"])
    title_exclude: list[str] = field(default_factory=lambda: [
        "intern", "new grad", "manager", "director", "head of", "vp "])
    allowed_regions: list[str] = field(default_factory=lambda: [
        "washington", "d.c.", "dc", "virginia", "maryland", "arlington", "reston",
        "mclean", "tysons", "herndon", "chantilly", "bethesda"])
    allow_remote_us: bool = True
    min_base_pay: int = 140_000
    reject_active_clearance: bool = True


@dataclass
class Verdict:
    ok: bool
    reasons: list[str]


def _remote_us(job: Job) -> bool:
    loc = job.location.lower()
    if "remote" not in loc and job.workplace != "remote":
        return False
    foreign = ("canada", "uk", "united kingdom", "london", "india", "emea", "apac",
               "europe", "germany", "australia", "singapore", "japan", "toronto")
    return not any(f in loc for f in foreign)


def max_posted_pay(text: str) -> int | None:
    """Highest dollar figure that looks like annual pay (>= $50k)."""
    vals = []
    for m in MONEY.finditer(text):
        n = int(m.group(1)) * 1000 if not m.group(2) else int(m.group(1) + m.group(2))
        if n >= 50_000:
            vals.append(n)
    return max(vals) if vals else None


def evaluate(job: Job, rules: Rules) -> Verdict:
    reasons: list[str] = []
    title = job.title.lower()
    if not any(k in title for k in rules.title_include):
        reasons.append("title not in target family")
    if any(k in title for k in rules.title_exclude):
        reasons.append("excluded seniority/type")

    loc = job.location.lower()
    in_region = any(re.search(rf"\b{re.escape(r)}\b", loc) for r in rules.allowed_regions)
    if not (in_region or (rules.allow_remote_us and _remote_us(job))):
        reasons.append(f"location not allowed: {job.location}")

    if rules.reject_active_clearance:
        m = ACTIVE_CLEARANCE.search(job.description)
        if m:
            window = job.description[max(0, m.start() - 80): m.end() + 80]
            if not ELIGIBILITY_ONLY.search(window):
                reasons.append("requires an active clearance")

    pay = max_posted_pay(job.pay + " " + job.description)
    if pay is not None and pay < rules.min_base_pay:
        reasons.append(f"posted pay below floor (${pay:,})")

    return Verdict(ok=not reasons, reasons=reasons)
