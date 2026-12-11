"""Command line: jobpilot scan | review | approve | export"""
from __future__ import annotations

import argparse
import csv
import json
import sys

from .models import Status
from .pipeline import Config, run
from .store import Store


def cmd_scan(args) -> int:
    cfg = Config.load(args.config)
    rep = run(cfg, Store(args.db))
    print(f"Fetched {rep.fetched} postings, {rep.new} new, {rep.filtered} filtered by rules.")
    print(f"Ready for approval ({len(rep.ready)}):", *rep.ready, sep="\n  ")
    print(f"Needs you ({len(rep.needs_human)}):", *rep.needs_human, sep="\n  ")
    print(f"Skipped by fit ({len(rep.skipped)}).")
    return 0


def cmd_review(args) -> int:
    rows = Store(args.db).by_status(Status.READY, Status.NEEDS_HUMAN)
    if not rows:
        print("Nothing waiting for review.")
    for r in rows:
        notes = json.loads(r["notes"] or "[]")
        flag = "NEEDS YOU" if r["status"] == Status.NEEDS_HUMAN.value else "ready"
        print(f"[{flag}] {r['score']:>3}  {r['company']}: {r['title']}  ({r['location']})")
        print(f"        {r['url']}")
        for n in notes:
            print(f"        - {n}")
    return 0


def cmd_approve(args) -> int:
    Store(args.db).set_status(args.key, Status.APPROVED if not args.skip else Status.SKIPPED)
    print("updated", args.key)
    return 0


def cmd_export(args) -> int:
    rows = Store(args.db).all()
    w = csv.writer(sys.stdout)
    w.writerow(["status", "score", "company", "title", "location", "pay", "url", "notes"])
    for r in rows:
        w.writerow([r["status"], r["score"], r["company"], r["title"], r["location"],
                    r["pay"], r["url"], "; ".join(json.loads(r["notes"] or "[]"))])
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="jobpilot", description="Human-in-the-loop job application agent")
    p.add_argument("--db", default="jobpilot.db")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--config", default="config.yaml"); s.set_defaults(f=cmd_scan)
    sub.add_parser("review").set_defaults(f=cmd_review)
    a = sub.add_parser("approve"); a.add_argument("key"); a.add_argument("--skip", action="store_true")
    a.set_defaults(f=cmd_approve)
    sub.add_parser("export").set_defaults(f=cmd_export)
    args = p.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    raise SystemExit(main())
