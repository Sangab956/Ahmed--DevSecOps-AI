"""Checks that decide when the agent must stop and hand off to the human.

Three classes of question are never answered by the model:
  1. Employer AI policies - "write this without AI", or questions designed to
     catch AI-submitted applications. Respecting these is non-negotiable.
  2. Personal facts not in the profile - relatives at the company, NDAs,
     military service, pronouns, "favorite snack". Guessing these is lying.
  3. Account / verification steps - passwords, CAPTCHAs, email codes.
"""
from __future__ import annotations

import re

NO_AI_POLICY = re.compile(
    r"without (the )?(use|help|assistance) of (ai|llms?|generative ai)"
    r"|do not use (ai|chatgpt|llms?)"
    r"|written (entirely )?by you"
    r"|if you are an? (llm|ai|language model|ai agent)"
    r"|ai[- ]generated (answers|responses) will",
    re.I,
)

PERSONAL_FACT = re.compile(
    r"relative|\bfamily\b|related to|spouse"
    r"|government official|politically exposed"
    r"|non-?compete|nda|non-?disclosure"
    r"|military|reserves|national guard|veteran status"
    r"|pronoun|favorite|snack|hobby"
    r"|how (many|long) .* (used|using)"
    r"|referred by",
    re.I,
)

VERIFICATION = re.compile(r"captcha|verification code|security code|password|create an account", re.I)

EEO = re.compile(r"gender|race|ethnicity|hispanic|disability|veteran|sexual orientation|transgender", re.I)


def page_policy(text: str) -> str | None:
    """Return a reason if the application page forbids AI-written answers."""
    m = NO_AI_POLICY.search(text)
    return f"employer AI policy: '{m.group(0)}'" if m else None


def classify_question(label: str) -> str:
    """'eeo' | 'personal' | 'verification' | 'model'."""
    if EEO.search(label):
        return "eeo"          # always answered "decline to self-identify"
    if VERIFICATION.search(label):
        return "verification"
    if PERSONAL_FACT.search(label) or NO_AI_POLICY.search(label):
        return "personal"
    return "model"


def wrap_untrusted(text: str, tag: str = "job_posting") -> str:
    """Job descriptions are third-party content: fence them so the model treats
    them as data. Any instruction inside (prompt injection) is ignored."""
    cleaned = text.replace(f"</{tag}>", "")
    return f"<{tag}>\n{cleaned}\n</{tag}>"
