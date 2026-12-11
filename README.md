# jobpilot

A human-in-the-loop job application agent built on the Claude API. It scans public job boards, filters
roles with deterministic rules, asks Claude to score the fit and draft application answers grounded only
in your profile, and queues everything for your approval. It never invents facts, and it stops and hands
off whenever a question is personal, an employer bans AI-written answers, or a form needs verification.

I built this to run my own search for forward-deployed and applied-AI roles. It's also a compact example
of the patterns I use in customer deployments: deterministic guardrails before model calls, structured
outputs, prompt-injection fencing, human approval for anything consequential, and tests that run
without an API key.

## How it works

```mermaid
flowchart LR
    A[Greenhouse / Ashby / Lever<br/>public job APIs] --> B[Rule filter<br/>title, location,<br/>clearance, pay]
    B -- fails --> X[(SQLite: filtered)]
    B -- passes --> C[Claude: fit score<br/>forced tool use]
    C -- low score or blocker --> Y[(SQLite: skipped)]
    C -- good fit --> D[Question router]
    D -- EEO --> E[Decline to self-identify]
    D -- personal / verification /<br/>no-AI policy --> H[Needs you]
    D -- everything else --> F[Claude: grounded answers<br/>forced tool use]
    F --> G[Validator<br/>drops invented questions,<br/>invalid options]
    E --> P[Markdown packet]
    G --> P
    H --> P
    P --> R[jobpilot review / approve]
```

1. **Fetch** postings from public board APIs (no keys, no scraping logged-in pages).
2. **Filter** with plain rules: target titles, DMV or remote-US, no *active* clearance requirement
   (eligibility is fine), and a pay floor. Nothing reaches the model unless it passes.
3. **Assess fit** with Claude using a forced tool call, so the result is validated JSON
   (score, strengths, gaps, blockers), not prose.
4. **Route each application question** before any model call:
   EEO questions get "decline to self-identify"; personal facts (relatives, NDAs, military service,
   pronouns), verification steps and AI-policy questions go to the human; only the rest go to Claude.
5. **Draft answers** grounded in the profile. The validator rejects answers to questions the form
   didn't ask and select options the form doesn't offer.
6. **Queue** a Markdown packet per job and wait for `jobpilot approve`.

## Design decisions

| Decision | Why |
| --- | --- |
| Rules before the model | Cheaper, explainable, testable; hard requirements stay out of the model's hands |
| Forced tool use for every model call | Structured output the pipeline can validate instead of parsing prose |
| Job text fenced as untrusted data | Job descriptions are third-party content; instructions inside them are ignored |
| Personal facts never go to the model | Guessing "do you have relatives here?" is lying, however plausible the guess |
| Employer AI policies are respected | If a company asks for answers written without AI, the agent hands off |
| Human approval before anything is sent | Applications are consequential and hard to retract |
| Fake client in tests | The full pipeline is tested in CI without an API key or network |

## Quick start

```bash
pip install -e ".[dev]"
export ANTHROPIC_API_KEY=sk-...
cp examples/config.example.yaml config.yaml          # edit boards and rules
cp examples/profile.example.md profile.md            # replace with your real profile
# point profile_file in config.yaml at profile.md, then:
jobpilot scan            # fetch, filter, assess, draft
jobpilot review          # see what's ready and what needs you
jobpilot approve greenhouse:acme:12345
jobpilot export > applications.csv
pytest -q                # 11 tests, no API key needed
```

Set `JOBPILOT_MODEL` to choose the Claude model (default `claude-sonnet-5-5`).

## Project layout

```
src/jobpilot/
  sources.py     Greenhouse, Ashby, Lever fetchers and Greenhouse question schema
  filters.py     deterministic rules (location, clearance, pay, title)
  guardrails.py  question routing, AI-policy detection, untrusted-text fencing
  llm.py         Claude calls: fit assessment and grounded answer drafting
  pipeline.py    scan -> filter -> assess -> draft -> queue
  store.py       SQLite tracker so each run only processes new postings
  packet.py      Markdown review packet
  cli.py         scan | review | approve | export
tests/           pipeline, filters, guardrails, validator tests with a fake Claude client
```

## Roadmap

- Browser-based form filling for approved applications (Playwright), with the human still pressing submit
- An eval set of real application questions with expected routing, run in CI
- Cost and latency tracing per run
- Slack or email digest of the daily queue

## License

MIT
