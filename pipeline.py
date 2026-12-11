"""scan -> filter -> assess -> draft -> queue for human approval."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import filters, llm, packet, sources
from .guardrails import page_policy
from .models import Status
from .store import Store


@dataclass
class Config:
    profile_text: str
    boards: dict[str, list[str]]
    rules: filters.Rules = field(default_factory=filters.Rules)
    min_score: int = 65
    max_assess: int = 25            # cap model calls per run
    packets_dir: Path = Path("packets")

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        raw = yaml.safe_load(Path(path).read_text())
        profile = Path(raw["profile_file"]).read_text() if "profile_file" in raw else raw["profile"]
        rules = filters.Rules(**raw.get("rules", {}))
        return cls(profile_text=profile, boards=raw["boards"], rules=rules,
                   min_score=raw.get("min_score", 65), max_assess=raw.get("max_assess", 25),
                   packets_dir=Path(raw.get("packets_dir", "packets")))


@dataclass
class RunReport:
    fetched: int = 0
    new: int = 0
    filtered: int = 0
    ready: list[str] = field(default_factory=list)
    needs_human: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def run(cfg: Config, store: Store, messages: llm.MessagesClient | None = None,
        fetch=sources.fetch_all, questions_for=sources.greenhouse_questions) -> RunReport:
    report = RunReport()
    jobs = fetch(cfg.boards)
    report.fetched = len(jobs)
    cfg.packets_dir.mkdir(parents=True, exist_ok=True)

    candidates = []
    for job in jobs:
        if not store.is_new(job):
            continue
        report.new += 1
        verdict = filters.evaluate(job, cfg.rules)
        if not verdict.ok:
            store.upsert(job, Status.FILTERED_OUT, notes=verdict.reasons)
            report.filtered += 1
            continue
        candidates.append(job)

    for job in candidates[: cfg.max_assess]:
        fit = llm.assess_fit(job, cfg.profile_text, messages)
        label = f"{job.company}: {job.title}"
        if fit.blockers or fit.score < cfg.min_score:
            store.upsert(job, Status.SKIPPED, fit.score, fit.blockers or [f"score {fit.score}"])
            report.skipped.append(label)
            continue

        policy = page_policy(job.description)
        qs = questions_for(job.company, job.job_id) if job.source == "greenhouse" else []
        answers = llm.draft_answers(job, qs, cfg.profile_text, messages) if qs else []
        md = packet.render(job, fit, answers)
        (cfg.packets_dir / f"{job.company}-{job.job_id}.md").write_text(md)

        human = [a.question for a in answers if a.needs_human]
        if policy:
            human.insert(0, policy)
        status = Status.NEEDS_HUMAN if human else Status.READY
        store.upsert(job, status, fit.score, human, md)
        (report.needs_human if human else report.ready).append(label)
    return report
