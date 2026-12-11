"""Turn a fit assessment plus drafted answers into a reviewable Markdown packet."""
from __future__ import annotations

from .models import DraftAnswer, FitAssessment, Job


def render(job: Job, fit: FitAssessment, answers: list[DraftAnswer]) -> str:
    lines = [
        f"# {job.title} - {job.company}",
        f"- Location: {job.location}",
        f"- Pay: {job.pay or 'not posted'}",
        f"- Posting: {job.url}",
        f"- Fit score: **{fit.score}/100** - {fit.summary}",
        "",
        "## Strengths",
        *[f"- {s}" for s in fit.strengths],
        "## Gaps",
        *[f"- {g}" for g in fit.gaps or ["None noted"]],
    ]
    if fit.blockers:
        lines += ["## Blockers", *[f"- {b}" for b in fit.blockers]]
    lines += ["", "## Draft answers"]
    for a in answers:
        if a.needs_human:
            lines.append(f"- [ ] **{a.question}** - _needs you_: {a.reason}")
        else:
            lines.append(f"- **{a.question}**\n  {a.answer}")
    return "\n".join(lines) + "\n"
