"""Core data types shared across the pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Status(str, Enum):
    NEW = "new"                # discovered, not yet assessed
    FILTERED_OUT = "filtered"  # failed a hard rule (location, clearance, pay)
    NEEDS_HUMAN = "needs_human"  # assessed, but a question needs the candidate
    READY = "ready"            # packet drafted, waiting for human approval
    APPROVED = "approved"      # human approved; candidate submits or automation submits
    SKIPPED = "skipped"        # human or model decided not to apply


@dataclass
class Job:
    source: str          # "greenhouse" | "ashby" | "lever"
    company: str         # board slug
    job_id: str
    title: str
    location: str
    url: str
    description: str = ""
    pay: str = ""
    workplace: str = ""  # remote / hybrid / onsite when the board says so

    @property
    def key(self) -> str:
        return f"{self.source}:{self.company}:{self.job_id}"


@dataclass
class Question:
    label: str
    required: bool
    kind: str = "text"                  # text | textarea | select | multi | boolean | file
    options: list[str] = field(default_factory=list)


@dataclass
class FitAssessment:
    score: int                 # 0-100
    summary: str
    strengths: list[str]
    gaps: list[str]
    blockers: list[str]        # hard reasons not to apply (e.g. active TS required)


@dataclass
class DraftAnswer:
    question: str
    answer: str | None         # None when a human must answer
    needs_human: bool
    reason: str = ""           # why it needs a human, or which profile fact was used
