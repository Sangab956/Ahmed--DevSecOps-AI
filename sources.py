"""Fetch postings from public applicant-tracking-system job board APIs.

All three APIs are public, read-only, and need no key:
  Greenhouse  https://boards-api.greenhouse.io/v1/boards/{slug}/jobs
  Ashby       https://api.ashbyhq.com/posting-api/job-board/{slug}
  Lever       https://api.lever.co/v0/postings/{slug}?mode=json
"""
from __future__ import annotations

import html
import re
from typing import Iterable

import httpx

from .models import Job, Question

TIMEOUT = httpx.Timeout(20.0)
_TAG = re.compile(r"<[^>]+>")


def _text(raw: str | None) -> str:
    """Greenhouse double-encodes HTML; unescape twice and strip tags."""
    if not raw:
        return ""
    s = html.unescape(html.unescape(raw))
    return re.sub(r"\s+", " ", _TAG.sub(" ", s)).strip()


def greenhouse(slug: str, client: httpx.Client) -> list[Job]:
    r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"})
    if r.status_code != 200:
        return []
    jobs = []
    for j in r.json().get("jobs", []):
        jobs.append(Job(
            source="greenhouse", company=slug, job_id=str(j["id"]), title=j["title"],
            location=(j.get("location") or {}).get("name", ""), url=j.get("absolute_url", ""),
            description=_text(j.get("content")),
        ))
    return jobs


def ashby(slug: str, client: httpx.Client) -> list[Job]:
    r = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
                   params={"includeCompensation": "true"})
    if r.status_code != 200:
        return []
    jobs = []
    for j in r.json().get("jobs", []):
        locs = [j.get("location", "")] + [l.get("location", "") for l in j.get("secondaryLocations", [])]
        comp = (j.get("compensation") or {}).get("compensationTierSummary", "")
        jobs.append(Job(
            source="ashby", company=slug, job_id=j["id"], title=j["title"],
            location="; ".join(filter(None, locs)), url=j.get("jobUrl", ""),
            description=j.get("descriptionPlain", ""), pay=comp,
            workplace=(j.get("workplaceType") or "").lower(),
        ))
    return jobs


def lever(slug: str, client: httpx.Client) -> list[Job]:
    r = client.get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    if r.status_code != 200:
        return []
    jobs = []
    for j in r.json():
        cats = j.get("categories") or {}
        sal = j.get("salaryRange") or {}
        pay = f"${sal['min']:,}-${sal['max']:,}" if sal.get("min") and sal.get("max") else ""
        desc = " ".join([j.get("descriptionPlain", ""), j.get("additionalPlain", "")] +
                        [_text(l.get("content")) for l in j.get("lists", [])])
        jobs.append(Job(
            source="lever", company=slug, job_id=j["id"], title=j["text"],
            location="; ".join(cats.get("allLocations") or [cats.get("location", "")]),
            url=j.get("hostedUrl", ""), description=desc.strip(), pay=pay,
            workplace=(j.get("workplaceType") or "").lower(),
        ))
    return jobs


FETCHERS = {"greenhouse": greenhouse, "ashby": ashby, "lever": lever}


def fetch_all(boards: dict[str, Iterable[str]]) -> list[Job]:
    """boards = {"greenhouse": ["databricks", ...], "ashby": [...], "lever": [...]}"""
    out: list[Job] = []
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": "jobpilot/0.1"}) as client:
        for source, slugs in boards.items():
            fetch = FETCHERS[source]
            for slug in slugs:
                try:
                    out.extend(fetch(slug, client))
                except (httpx.HTTPError, ValueError, KeyError):
                    continue  # one bad board shouldn't stop the scan
    return out


def greenhouse_questions(slug: str, job_id: str, client: httpx.Client | None = None) -> list[Question]:
    """Required/optional application questions for a Greenhouse posting."""
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT)
    try:
        r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{job_id}",
                       params={"questions": "true"})
        r.raise_for_status()
        qs = []
        for q in r.json().get("questions", []):
            fields = q.get("fields") or [{}]
            ftype = fields[0].get("type", "input_text")
            kind = {"input_text": "text", "textarea": "textarea", "input_file": "file",
                    "multi_value_single_select": "select",
                    "multi_value_multi_select": "multi"}.get(ftype, "text")
            opts = [v.get("label", "") for v in fields[0].get("values", [])]
            qs.append(Question(label=q.get("label", ""), required=bool(q.get("required")),
                               kind=kind, options=opts))
        return qs
    finally:
        if own:
            client.close()
