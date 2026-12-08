---
name: elemental-agent-team
description: >-
  Orchestrate a 3-tier Gemini 4 software engineering agent team following the
  Neon -> Hydrogen -> Carbon pipeline (Plan with Neon, parallel code execution
  with Hydrogen, deep audit and fix-loop verification with Carbon). Use when
  the user asks to run the Neon/Hydrogen/Carbon agent team, elemental agent
  team, or multi-model coding workflow in Antigravity Web, mobile, CLI, or IDE.
---

# Elemental Agent Team (Gemini 4 Neon -> Hydrogen -> Carbon)

Run a structured 3-tier software engineering team directly inside Antigravity
(including Antigravity Web on mobile or desktop):

1. **Gemini 4 Neon (`model="inherit"`) — Planner & Architect**: Explores the
   codebase, defines interfaces/contracts, and splits the task into
   non-overlapping file slices.
2. **Gemini 4 Hydrogen (`model="flash"`) — Parallel Coding Workers**: Implements
   each slice and its unit tests concurrently for high speed and low cost.
3. **Gemini 4 Carbon (`model="pro"`) — Deep Reviewer & Auditor**: Performs a
   frontier-level audit of the full diff, architecture, edge cases, security,
   and test results. Keeps review context across automated fix rounds until
   approved.

> **Prerequisite**: Keep the parent conversation on **Gemini 4 Neon** so that
> `model="inherit"` maps to Neon, `model="flash"` maps to the fast Hydrogen
> tier, and `model="pro"` maps to the heavy Carbon tier.

## Mode 1: Automated Pipeline (`run_workflow`) — Default

Use this mode whenever the user gives a coding, refactoring, feature, or bugfix
request and wants the Neon -> Hydrogen -> Carbon pipeline to run end-to-end.

### Steps

1. Confirm the task scope briefly if ambiguous; otherwise launch immediately.
2. Call `run_workflow` with the bundled workflow script:
   - `ScriptPath`: `<workspace_root>/.agents/skills/elemental-agent-team/scripts/team_workflow.py` (resolve `<workspace_root>` to the absolute path of this repository; if running outside this repo, fall back to `/home/user/.gemini/config/skills/elemental-agent-team/scripts/team_workflow.py`)
   - `Description`: Short 1-line summary (e.g., `"Neon -> Hydrogen -> Carbon: implement auth middleware"`)
   - `Args`:
     ```json
     {
       "task": "<exact user software engineering requirement>",
       "max_workers": 4,
       "max_rounds": 2,
       "test_command": "",
       "focus_paths": []
     }
     ```
     - Set `test_command` only if you already know the repo's exact test/build
       command; leave empty to let the team auto-detect it.
     - Set `focus_paths` to limit exploration to specific directories/files when
       working in a large monorepo.
3. Wait for the workflow notification (do not poll).
4. Present a **mobile-friendly summary** when the workflow finishes:
   - Overall status (`APPROVED` or `NEEDS_ATTENTION`)
   - Brief plan summary (Neon)
   - Files created/modified & worker summary (Hydrogen)
   - Build/test verification result
   - Deep audit findings & verdict (Carbon)
   - Any remaining blockers or recommended next step

## Mode 2: Interactive Multi-Agent Board (`/teamwork`)

When the user explicitly runs `/teamwork` or `/swarm` and wants live, named
agents on the shared Swarm board pinned to exact model names (`Gemini 4 Neon`,
`Gemini 4 Hydrogen`, `Gemini 4 Carbon`), follow the playbook in
[references/teamwork-playbook.md](./references/teamwork-playbook.md).

## Guardrails

- **Disjoint file ownership**: Neon's plan must assign distinct files to each
  parallel Hydrogen worker so concurrent edits never collide.
- **Real verification**: Never mark work complete without running the project's
  build/lint/test commands (or explicitly stating why no test suite exists).
- **Bounded fix loops**: Cap Carbon -> Hydrogen fix rounds at `max_rounds`
  (default `2`, max `4`) to prevent runaway token usage.
