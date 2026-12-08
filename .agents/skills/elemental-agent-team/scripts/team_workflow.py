"""Elemental Agent Team Workflow: Gemini 4 Neon -> Hydrogen -> Carbon.

Orchestrates a 5-phase software engineering pipeline via Antigravity's
`run_workflow` primitives (`phase`, `log`, `agent`, `parallel`).

Model tier mapping (run parent conversation on Gemini 4 Neon):
  - Planner / Architect : model="inherit" (Gemini 4 Neon)
  - Parallel Workers    : model="flash"   (Gemini 4 Hydrogen tier)
  - Build / Test Runner : model="flash"   (Gemini 4 Hydrogen tier)
  - Deep Auditor        : model="pro"     (Gemini 4 Carbon tier)

Expected `args`:
  - task (str, required): Software engineering task to execute.
  - max_workers (int, optional, default 4): Max parallel Hydrogen workers (1..8).
  - max_rounds (int, optional, default 2): Max Carbon review -> Hydrogen fix loops (1..4).
  - test_command (str, optional): Explicit build/test command (auto-detected if empty).
  - focus_paths (list[str], optional): Specific directories or files to focus on.
"""

import json

# ---------------------------------------------------------------------------
# Parse & validate inputs
# ---------------------------------------------------------------------------
task = (args.get("task") or "").strip()
if not task:
    raise ValueError("Missing required argument 'task' in workflow Args.")

max_workers = max(1, min(8, int(args.get("max_workers") or 4)))
max_rounds = max(1, min(4, int(args.get("max_rounds") or 2)))
test_command = (args.get("test_command") or "").strip()
focus_paths = args.get("focus_paths") or []
workspace_info = WORKSPACES[0] if WORKSPACES else "(no active workspace)"

# ---------------------------------------------------------------------------
# Structured JSON schemas for every agent stage
# ---------------------------------------------------------------------------
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "architecture_notes": {"type": "string"},
        "shared_contracts": {"type": "string"},
        "detected_test_command": {"type": "string"},
        "subtasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "owned_files": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "instructions": {"type": "string"},
                    "acceptance_criteria": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["id", "title", "owned_files", "instructions", "acceptance_criteria"],
            },
        },
    },
    "required": [
        "summary",
        "architecture_notes",
        "shared_contracts",
        "detected_test_command",
        "subtasks",
    ],
}

WORKER_SCHEMA = {
    "type": "object",
    "properties": {
        "subtask_id": {"type": "string"},
        "status": {"type": "string", "enum": ["done", "blocked"]},
        "files_modified": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "notes_or_risks": {"type": "string"},
    },
    "required": ["subtask_id", "status", "files_modified", "summary", "notes_or_risks"],
}

VERIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "command_used": {"type": "string"},
        "passed": {"type": "boolean"},
        "exit_summary": {"type": "string"},
        "failing_details": {"type": "string"},
        "changed_files": {"type": "array", "items": {"type": "string"}},
        "diff_summary": {"type": "string"},
    },
    "required": [
        "command_used",
        "passed",
        "exit_summary",
        "failing_details",
        "changed_files",
        "diff_summary",
    ],
}

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["APPROVED", "NEEDS_FIX"]},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "high", "medium", "low"],
                    },
                    "file": {"type": "string"},
                    "description": {"type": "string"},
                    "suggested_fix": {"type": "string"},
                },
                "required": ["id", "severity", "file", "description", "suggested_fix"],
            },
        },
    },
    "required": ["verdict", "confidence", "summary", "findings"],
}

# ---------------------------------------------------------------------------
# Phase 1: Gemini 4 Neon — Plan & Decompose
# ---------------------------------------------------------------------------
phase("Phase 1 · Neon (Planner & Architect)")
log(f"Workspace: {workspace_info}")
log(f"Task: {task}")

focus_hint = (
    f"Focus paths provided by user: {', '.join(focus_paths)}"
    if focus_paths
    else "No specific focus paths; inspect the workspace structure as needed."
)
test_hint = (
    f"User-specified test/build command: `{test_command}`"
    if test_command
    else "Auto-detect the appropriate build/lint/test command from project files (e.g. package.json, pyproject.toml, Cargo.toml, go.mod, Makefile)."
)

plan = await agent(
    f"""You are **Gemini 4 Neon**, the Lead Planner & Architect of a 3-tier software engineering team (Neon -> Hydrogen -> Carbon).

Goal:
{task}

Context:
- Workspace: {workspace_info}
- {focus_hint}
- {test_hint}
- Maximum parallel Hydrogen workers: {max_workers}

Instructions:
1. Inspect the existing codebase structure and relevant files first. Do NOT edit code in this phase.
2. Design clean interfaces, types, and shared contracts so parallel workers stay 100% consistent.
3. Split the implementation into 1 to {max_workers} concrete subtasks.
4. CRITICAL: Assign **strictly disjoint `owned_files`** to each subtask so no two parallel Hydrogen workers edit the same file simultaneously. If a task only touches 1-2 tightly coupled files, return just 1 subtask.
5. Include unit tests in the appropriate subtasks' acceptance criteria.
6. Return your structured plan via the `finish` tool.
""",
    schema=PLAN_SCHEMA,
    role="Neon · Planner & Architect",
    model="inherit",
)

subtasks = plan["subtasks"][:max_workers]
effective_test_cmd = test_command or plan.get("detected_test_command", "").strip()
log(f"Neon plan ready: {plan['summary']}")
log(f"Subtasks: {len(subtasks)} | Test command: {effective_test_cmd or '(auto-detect)'}")

# ---------------------------------------------------------------------------
# Phase 2: Gemini 4 Hydrogen — Parallel Implementation
# ---------------------------------------------------------------------------
phase("Phase 2 · Hydrogen (Parallel Workers)")


def make_worker(subtask):
    owned = ", ".join(subtask["owned_files"]) or "(new files per instructions)"
    criteria = "\n".join(f"- {c}" for c in subtask["acceptance_criteria"])
    return agent(
        f"""You are a **Gemini 4 Hydrogen** fast coding worker executing subtask `{subtask['id']}` in parallel with teammates.

Overall Goal:
{task}

Architecture Notes (from Neon):
{plan['architecture_notes']}

Shared Contracts (MUST follow strictly):
{plan['shared_contracts']}

Your Subtask: {subtask['title']}
Strictly Owned Files (ONLY create/edit these files):
{owned}

Detailed Instructions:
{subtask['instructions']}

Acceptance Criteria:
{criteria}

Rules:
- Read relevant existing files before editing.
- Do NOT edit files outside your owned list to prevent conflicts with parallel workers.
- Write clean, idiomatic, production-ready code and unit tests.
- Report your completed changes via the `finish` tool.
""",
        schema=WORKER_SCHEMA,
        role=f"Hydrogen · {subtask['id']}: {subtask['title'][:36]}",
        model="flash",
    )


worker_results = await parallel(subtasks, make_worker) if subtasks else []
for wr in worker_results:
    log(f"[{wr['subtask_id']}] {wr['status']} — files: {', '.join(wr['files_modified'])}")

# ---------------------------------------------------------------------------
# Helper: Verification agent (runs build/tests + summarizes git diff)
# ---------------------------------------------------------------------------
async def run_verification(round_label):
    return await agent(
        f"""You are the **Verification Runner** ({round_label}).

Instructions:
1. Run the project's build/lint/test command: `{effective_test_cmd or '(detect and run the repo test/build command; if none exists, run syntax/type checks on all modified files)'}`.
2. Collect the list of changed/created files and a concise diff summary (using `git status` / `git diff --stat` if inside a git repo, or listing modified files).
3. Do NOT edit source files; only inspect and run verification commands.
4. Report exact results via the `finish` tool.
""",
        schema=VERIFY_SCHEMA,
        role=f"Hydrogen · Verify ({round_label})",
        model="flash",
    )


# ---------------------------------------------------------------------------
# Phase 3 & 4: Verify -> Gemini 4 Carbon Deep Audit -> Bounded Fix Loop
# ---------------------------------------------------------------------------
phase("Phase 3 · Build & Test Verification")
verify_result = await run_verification("Round 1")
log(f"Verify passed={verify_result['passed']} | cmd={verify_result['command_used']}")

phase("Phase 4 · Carbon (Deep Audit & Review)")
carbon_reviewer = agent(
    f"""You are **Gemini 4 Carbon**, the frontier Principal Engineer & Security Auditor for this 3-tier team (Neon -> Hydrogen -> Carbon).

Your job:
- Audit the actual code changes in the workspace against the user's goal, Neon's architecture, and verification results.
- Read the modified files directly before making judgments — never guess from summaries alone.
- Check for correctness bugs, edge cases, concurrency/race conditions, security vulnerabilities, broken contracts across parallel workers, and missing tests.
- Be pragmatic and decisive:
  - Return `APPROVED` if tests pass and there are NO `critical` or `high` issues (minor nits can be noted as `low` without blocking).
  - Return `NEEDS_FIX` if tests fail OR there are any `critical`/`high` issues, with concrete `file` paths and exact `suggested_fix` instructions.
- Do NOT edit files yourself; return your structured audit via `finish`.
""",
    role="Carbon · Deep Auditor",
    model="pro",
)

review_prompt = f"""Audit Round 1 for goal:
{task}

Neon's Plan Summary:
{plan['summary']}

Shared Contracts:
{plan['shared_contracts']}

Worker Reports:
{json.dumps(worker_results, indent=2)}

Verification Results:
{json.dumps(verify_result, indent=2)}

Read the changed files in the workspace, verify every contract and edge case, and return your structured verdict.
"""

verdict = await carbon_reviewer(review_prompt, REVIEW_SCHEMA)
log(f"Carbon Round 1 verdict: {verdict['verdict']} (confidence={verdict['confidence']}) — {verdict['summary']}")

# ---------------------------------------------------------------------------
# Phase 5: Bounded Automated Fix Loop (Hydrogen -> Verify -> Carbon)
# ---------------------------------------------------------------------------
fix_history = []
current_round = 1

while verdict["verdict"] == "NEEDS_FIX" and current_round < max_rounds:
    current_round += 1
    phase(f"Phase 5 · Fix Loop (Round {current_round})")

    actionable = [
        f for f in verdict.get("findings", [])
        if f["severity"] in ("critical", "high", "medium")
    ]
    if not actionable and not verify_result["passed"]:
        actionable = [
            {
                "id": "TEST-FAIL",
                "severity": "critical",
                "file": "(test suite / failing files)",
                "description": verify_result["failing_details"] or verify_result["exit_summary"],
                "suggested_fix": "Fix the failing tests/build errors reported by verification.",
            }
        ]

    # Group findings by file so parallel Hydrogen fixers never touch the same file
    grouped_by_file = {}
    for finding in actionable:
        target_file = (finding.get("file") or "(general)").strip()
        grouped_by_file.setdefault(target_file, []).append(finding)

    fix_groups = list(grouped_by_file.items())[:max_workers]
    log(f"Dispatching {len(fix_groups)} parallel Hydrogen fixer(s) for {len(actionable)} finding(s)")

    def make_fixer(group):
        target_file, items = group
        return agent(
            f"""You are a **Gemini 4 Hydrogen** bug-fix worker resolving Carbon audit findings for `{target_file}`.

Overall Goal:
{task}

Assigned File / Scope: `{target_file}`
Findings to resolve:
{json.dumps(items, indent=2)}

Latest Verification Output:
{verify_result['failing_details'] or verify_result['exit_summary']}

Instructions:
- Inspect `{target_file}` and apply clean, minimal, complete fixes for every finding above.
- Avoid editing unrelated files owned by other parallel fixers.
- Report your fix via the `finish` tool.
""",
            schema=WORKER_SCHEMA,
            role=f"Hydrogen Fix · {target_file[-32:]}",
            model="flash",
        )

    fix_results = await parallel(fix_groups, make_fixer) if fix_groups else []
    verify_result = await run_verification(f"Round {current_round}")
    log(f"Re-verify passed={verify_result['passed']}")

    verdict = await carbon_reviewer(
        f"""Re-audit Round {current_round} after Hydrogen fixes.

Fix Reports:
{json.dumps(fix_results, indent=2)}

Updated Verification Results:
{json.dumps(verify_result, indent=2)}

Re-read the modified files to confirm all prior critical/high findings are genuinely resolved and no regressions were introduced.
""",
        REVIEW_SCHEMA,
    )
    log(f"Carbon Round {current_round} verdict: {verdict['verdict']} — {verdict['summary']}")
    fix_history.append({
        "round": current_round,
        "fixes": fix_results,
        "verify": verify_result,
        "verdict": verdict,
    })

del carbon_reviewer

# ---------------------------------------------------------------------------
# Final structured summary output (mobile-friendly)
# ---------------------------------------------------------------------------
phase("Complete")
final_report = {
    "status": verdict["verdict"],
    "rounds_used": current_round,
    "plan_summary": plan["summary"],
    "changed_files": verify_result.get("changed_files", []),
    "tests_passed": verify_result.get("passed", False),
    "test_command": verify_result.get("command_used", ""),
    "carbon_verdict": verdict,
    "worker_count": len(worker_results),
    "fix_rounds": len(fix_history),
}
print(json.dumps(final_report, indent=2))
