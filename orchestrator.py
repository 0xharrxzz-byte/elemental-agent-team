"""Core 3-tier orchestrator: Gemini 4 Neon -> Hydrogen -> Carbon.

Uses only the Python standard library so the app runs anywhere without
pip installs. Calls the official Gemini REST API when an API key is provided,
or runs a realistic simulated pipeline in Demo Mode.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

DEFAULT_MODELS = {
    "neon": "gemini-4-neon",
    "hydrogen": "gemini-4-hydrogen",
    "carbon": "gemini-4-carbon",
}

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


@dataclass
class PipelineConfig:
    api_key: str = ""
    neon_model: str = DEFAULT_MODELS["neon"]
    hydrogen_model: str = DEFAULT_MODELS["hydrogen"]
    carbon_model: str = DEFAULT_MODELS["carbon"]
    max_workers: int = 3
    max_rounds: int = 2
    demo_mode: bool = False
    timeout_seconds: int = 120


EmitFn = Callable[[str, Dict[str, Any]], None]


def extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from raw model text or fenced markdown."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty model response; expected JSON object.")

    # Strip ```json ... ``` fences if present
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError(f"Could not locate JSON object in response: {text[:200]}")
        parsed = json.loads(text[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object from model.")
    return parsed


class GeminiClient:
    """Minimal standard-library client for Gemini generateContent REST API."""

    def __init__(self, api_key: str, timeout_seconds: int = 120) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def generate_json(
        self,
        model: str,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        url = f"{API_BASE}/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"Gemini API error ({exc.code}) on {model}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Network error calling {model}: {exc.reason}") from exc

        candidates = body.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"No candidates returned from {model}: {body}")

        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        return extract_json_object(text)


class DemoGeminiClient:
    """Deterministic local simulator for testing the UI/pipeline without API calls."""

    def __init__(self, simulate_fix_loop: bool = True, delay: float = 0.25) -> None:
        self.simulate_fix_loop = simulate_fix_loop
        self.delay = delay
        self._review_calls = 0

    def generate_json(
        self,
        model: str,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        if self.delay > 0:
            time.sleep(self.delay)

        if "Neon" in system_instruction:
            return {
                "summary": "Arsitektur modular 3 komponen: inti layanan, layer validasi, dan unit test.",
                "architecture_notes": (
                    "Pisahkan business logic dari I/O agar mudah diuji. "
                    "Setiap worker memiliki kepemilikan file yang terpisah."
                ),
                "shared_contracts": (
                    "TaskService.execute(payload: dict) -> dict; "
                    "ValidationError(ValueError) untuk input tidak valid."
                ),
                "subtasks": [
                    {
                        "id": "T1",
                        "title": "Core Service & Data Model",
                        "file": "src/service.py",
                        "instructions": "Implementasikan kelas TaskService dan fungsi inti sesuai kontrak.",
                    },
                    {
                        "id": "T2",
                        "title": "Input Validator & Error Guard",
                        "file": "src/validator.py",
                        "instructions": "Buat validasi skema input dan sanitasi data secara ketat.",
                    },
                    {
                        "id": "T3",
                        "title": "Automated Unit Tests",
                        "file": "tests/test_service.py",
                        "instructions": "Tulis unit test untuk skenario sukses dan edge cases.",
                    },
                ],
            }

        if "Hydrogen" in system_instruction:
            if "FIX_MODE" in prompt:
                return {
                    "file": "src/validator.py",
                    "summary": "Menambahkan guard batas panjang payload dan penanganan tipe None.",
                    "code": (
                        "def validate_payload(payload: dict) -> dict:\n"
                        "    if not isinstance(payload, dict):\n"
                        "        raise ValueError('Payload must be a JSON object')\n"
                        "    title = (payload.get('title') or '').strip()\n"
                        "    if not title or len(title) > 200:\n"
                        "        raise ValueError('Title must be 1..200 chars')\n"
                        "    return {'title': title}\n"
                    ),
                }

            match = re.search(r"Target file:\s*([^\n]+)", prompt)
            target_file = match.group(1).strip() if match else "src/module.py"
            if "validator" in target_file:
                code = (
                    "def validate_payload(payload: dict) -> dict:\n"
                    "    title = payload.get('title', '').strip()\n"
                    "    if not title:\n"
                    "        raise ValueError('Title is required')\n"
                    "    return {'title': title}\n"
                )
            elif "test" in target_file:
                code = (
                    "import unittest\n"
                    "from src.validator import validate_payload\n\n"
                    "class TestValidator(unittest.TestCase):\n"
                    "    def test_valid_title(self):\n"
                    "        self.assertEqual(validate_payload({'title': ' Demo '}), {'title': 'Demo'})\n"
                )
            else:
                code = (
                    "from src.validator import validate_payload\n\n"
                    "class TaskService:\n"
                    "    def execute(self, payload: dict) -> dict:\n"
                    "        clean = validate_payload(payload)\n"
                    "        return {'status': 'ok', 'data': clean}\n"
                )
            return {
                "file": target_file,
                "summary": f"Implementasi awal untuk {target_file} selesai sesuai kontrak Neon.",
                "code": code,
            }

        # Carbon reviewer
        self._review_calls += 1
        if self.simulate_fix_loop and self._review_calls == 1:
            return {
                "verdict": "NEEDS_FIX",
                "confidence": "high",
                "summary": "Ditemukan 1 isu high-severity pada validasi tipe & batas panjang input.",
                "findings": [
                    {
                        "id": "C-01",
                        "severity": "high",
                        "file": "src/validator.py",
                        "description": "validate_payload tidak memeriksa tipe dict/None dan tidak membatasi panjang title.",
                        "suggested_fix": "Tambahkan pemeriksaan isinstance(payload, dict), guard None, dan batas len(title) <= 200.",
                    }
                ],
            }

        return {
            "verdict": "APPROVED",
            "confidence": "high",
            "summary": "Seluruh kontrak antar-modul konsisten, edge case input aman, dan unit test terverifikasi.",
            "findings": [],
        }


class ElementalTeamOrchestrator:
    """Runs the 3-tier Neon -> Hydrogen -> Carbon engineering pipeline."""

    def __init__(
        self,
        config: PipelineConfig,
        client: Optional[Any] = None,
    ) -> None:
        self.config = config
        if client is not None:
            self.client = client
        elif config.demo_mode or not (config.api_key or os.environ.get("GEMINI_API_KEY")):
            self.client = DemoGeminiClient()
        else:
            key = config.api_key or os.environ.get("GEMINI_API_KEY", "")
            self.client = GeminiClient(api_key=key, timeout_seconds=config.timeout_seconds)

    def run(self, task: str, emit: Optional[EmitFn] = None) -> Dict[str, Any]:
        task = (task or "").strip()
        if not task:
            raise ValueError("Task description cannot be empty.")

        def _emit(event: str, data: Dict[str, Any]) -> None:
            if emit:
                emit(event, data)

        max_workers = max(1, min(6, int(self.config.max_workers)))
        max_rounds = max(1, min(3, int(self.config.max_rounds)))
        is_demo = isinstance(self.client, DemoGeminiClient)

        _emit(
            "run_started",
            {
                "task": task,
                "demo_mode": is_demo,
                "models": {
                    "neon": self.config.neon_model,
                    "hydrogen": self.config.hydrogen_model,
                    "carbon": self.config.carbon_model,
                },
            },
        )

        # ------------------------------------------------------------------
        # Stage 1: Gemini 4 Neon — Planner & Architect
        # ------------------------------------------------------------------
        _emit("phase", {"stage": "neon", "status": "running", "label": "Neon merencanakan arsitektur..."})
        plan = self.client.generate_json(
            model=self.config.neon_model,
            system_instruction=(
                "You are Gemini 4 Neon, Lead Software Architect & Planner. "
                "Respond ONLY with valid JSON containing keys: "
                "summary (str), architecture_notes (str), shared_contracts (str), "
                "subtasks (list of objects with id, title, file, instructions). "
                "Assign strictly distinct `file` paths to each subtask."
            ),
            prompt=(
                f"Break down this software engineering task into 1 to {max_workers} parallel subtasks:\n\n"
                f"Task:\n{task}\n\n"
                "Include a unit test subtask. Keep file paths disjoint."
            ),
            temperature=0.2,
        )
        subtasks = (plan.get("subtasks") or [])[:max_workers]
        _emit("neon_done", {"plan": plan, "subtask_count": len(subtasks)})

        # ------------------------------------------------------------------
        # Stage 2: Gemini 4 Hydrogen — Parallel Execution
        # ------------------------------------------------------------------
        _emit(
            "phase",
            {
                "stage": "hydrogen",
                "status": "running",
                "label": f"Hidrogen mengeksekusi {len(subtasks)} worker paralel...",
            },
        )

        def run_worker(subtask: Dict[str, Any]) -> Dict[str, Any]:
            result = self.client.generate_json(
                model=self.config.hydrogen_model,
                system_instruction=(
                    "You are Gemini 4 Hydrogen, a fast parallel coding worker. "
                    "Respond ONLY with valid JSON containing keys: "
                    "file (str), summary (str), code (str)."
                ),
                prompt=(
                    f"Overall task: {task}\n"
                    f"Architecture: {plan.get('architecture_notes', '')}\n"
                    f"Shared contracts: {plan.get('shared_contracts', '')}\n"
                    f"Subtask ID: {subtask.get('id', 'T1')}\n"
                    f"Title: {subtask.get('title', '')}\n"
                    f"Target file: {subtask.get('file', 'src/module.py')}\n"
                    f"Instructions: {subtask.get('instructions', '')}\n"
                ),
                temperature=0.2,
            )
            result.setdefault("file", subtask.get("file", "src/module.py"))
            result["subtask_id"] = subtask.get("id", "")
            result["title"] = subtask.get("title", "")
            return result

        artifacts: Dict[str, Dict[str, Any]] = {}
        worker_outputs: List[Dict[str, Any]] = []
        if subtasks:
            with ThreadPoolExecutor(max_workers=len(subtasks)) as pool:
                futures = {pool.submit(run_worker, st): st for st in subtasks}
                for fut in as_completed(futures):
                    res = fut.result()
                    worker_outputs.append(res)
                    artifacts[res["file"]] = res
                    _emit("worker_done", res)

        # Keep deterministic ordering by subtask id
        order = {st.get("id", ""): idx for idx, st in enumerate(subtasks)}
        worker_outputs.sort(key=lambda r: order.get(r.get("subtask_id", ""), 999))
        _emit("hydrogen_done", {"files": list(artifacts.keys())})

        # ------------------------------------------------------------------
        # Stage 3: Gemini 4 Carbon — Deep Audit & Optional Fix Loop
        # ------------------------------------------------------------------
        verdict: Dict[str, Any] = {}
        rounds_used = 0
        fix_history: List[Dict[str, Any]] = []

        for round_idx in range(1, max_rounds + 1):
            rounds_used = round_idx
            _emit(
                "phase",
                {
                    "stage": "carbon",
                    "status": "running",
                    "label": f"Karbon mengaudit mendalam (Putaran {round_idx})...",
                },
            )
            verdict = self.client.generate_json(
                model=self.config.carbon_model,
                system_instruction=(
                    "You are Gemini 4 Carbon, Principal Engineer & Security Auditor. "
                    "Respond ONLY with valid JSON containing keys: "
                    "verdict ('APPROVED' or 'NEEDS_FIX'), confidence ('high'|'medium'|'low'), "
                    "summary (str), findings (list of {id, severity, file, description, suggested_fix}). "
                    "Return APPROVED when there are no critical or high issues."
                ),
                prompt=(
                    f"Audit Round {round_idx} for task:\n{task}\n\n"
                    f"Architecture & Contracts:\n{json.dumps(plan, indent=2)}\n\n"
                    f"Generated Code Artifacts:\n{json.dumps(list(artifacts.values()), indent=2)}\n"
                ),
                temperature=0.1,
            )
            _emit("carbon_review", {"round": round_idx, "verdict": verdict})

            if verdict.get("verdict") != "NEEDS_FIX" or round_idx >= max_rounds:
                break

            actionable = [
                f for f in (verdict.get("findings") or [])
                if f.get("severity") in ("critical", "high", "medium")
            ]
            if not actionable:
                break

            grouped: Dict[str, List[Dict[str, Any]]] = {}
            for finding in actionable:
                f_path = (finding.get("file") or next(iter(artifacts), "src/module.py")).strip()
                grouped.setdefault(f_path, []).append(finding)

            _emit(
                "phase",
                {
                    "stage": "hydrogen_fix",
                    "status": "running",
                    "label": f"Hidrogen memperbaiki {len(grouped)} file berdasarkan audit Karbon...",
                },
            )

            def run_fixer(file_path: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
                current_code = artifacts.get(file_path, {}).get("code", "")
                fixed = self.client.generate_json(
                    model=self.config.hydrogen_model,
                    system_instruction=(
                        "You are Gemini 4 Hydrogen executing targeted bug fixes from Carbon's audit. "
                        "Respond ONLY with valid JSON containing keys: file (str), summary (str), code (str)."
                    ),
                    prompt=(
                        f"FIX_MODE\nTarget file: {file_path}\n\n"
                        f"Current Code:\n{current_code}\n\n"
                        f"Audit Findings to Fix:\n{json.dumps(items, indent=2)}\n"
                    ),
                    temperature=0.1,
                )
                fixed.setdefault("file", file_path)
                fixed["fixed_in_round"] = round_idx
                return fixed

            round_fixes: List[Dict[str, Any]] = []
            with ThreadPoolExecutor(max_workers=min(max_workers, len(grouped))) as pool:
                futures = [pool.submit(run_fixer, fp, items) for fp, items in grouped.items()]
                for fut in as_completed(futures):
                    fix_res = fut.result()
                    artifacts[fix_res["file"]] = {
                        **artifacts.get(fix_res["file"], {}),
                        **fix_res,
                    }
                    round_fixes.append(fix_res)
                    _emit("fix_done", fix_res)

            fix_history.append({"round": round_idx, "fixes": round_fixes})

        final_result = {
            "status": verdict.get("verdict", "APPROVED"),
            "demo_mode": is_demo,
            "rounds_used": rounds_used,
            "plan": plan,
            "artifacts": list(artifacts.values()),
            "verdict": verdict,
            "fix_history": fix_history,
        }
        _emit("complete", final_result)
        return final_result
