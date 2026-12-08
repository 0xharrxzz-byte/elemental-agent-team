"""Unit tests for the Elemental Agent Team (Neon -> Hydrogen -> Carbon)."""

import json
import threading
import unittest
import urllib.request

from app import create_server
from orchestrator import (
    DemoGeminiClient,
    ElementalTeamOrchestrator,
    PipelineConfig,
    extract_json_object,
)


class TestJsonExtraction(unittest.TestCase):
    def test_extracts_plain_and_fenced_json(self) -> None:
        self.assertEqual(extract_json_object('{"a": 1}'), {"a": 1})
        fenced = "Here is the output:\n```json\n{\"status\": \"ok\"}\n```"
        self.assertEqual(extract_json_object(fenced), {"status": "ok"})

    def test_rejects_empty_or_non_object(self) -> None:
        with self.assertRaises(ValueError):
            extract_json_object("")
        with self.assertRaises(ValueError):
            extract_json_object("[1, 2, 3]")


class TestOrchestratorPipeline(unittest.TestCase):
    def test_full_neon_hydrogen_carbon_fix_loop(self) -> None:
        events = []
        config = PipelineConfig(max_workers=3, max_rounds=2, demo_mode=True)
        client = DemoGeminiClient(simulate_fix_loop=True, delay=0.0)
        orch = ElementalTeamOrchestrator(config=config, client=client)

        result = orch.run(
            task="Build a validated task service with unit tests",
            emit=lambda ev, data: events.append((ev, data)),
        )

        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["rounds_used"], 2)
        self.assertEqual(len(result["artifacts"]), 3)
        self.assertEqual(len(result["fix_history"]), 1)

        event_names = [e[0] for e in events]
        self.assertIn("run_started", event_names)
        self.assertIn("neon_done", event_names)
        self.assertIn("hydrogen_done", event_names)
        self.assertIn("fix_done", event_names)
        self.assertIn("complete", event_names)

        # Ensure validator artifact received Carbon's fix
        by_file = {a["file"]: a for a in result["artifacts"]}
        self.assertIn("isinstance(payload, dict)", by_file["src/validator.py"]["code"])

    def test_single_pass_approval(self) -> None:
        config = PipelineConfig(max_workers=2, max_rounds=2, demo_mode=True)
        client = DemoGeminiClient(simulate_fix_loop=False, delay=0.0)
        orch = ElementalTeamOrchestrator(config=config, client=client)

        result = orch.run(task="Simple utility")
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["rounds_used"], 1)
        self.assertEqual(len(result["artifacts"]), 2)


class TestHttpServer(unittest.TestCase):
    def setUp(self) -> None:
        self.server = create_server(host="127.0.0.1", port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_health_and_sse_run_endpoint(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health") as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(body["status"], "ok")
            self.assertEqual(body["models"]["neon"], "gemini-4-neon")
            self.assertEqual(body["models"]["hydrogen"], "gemini-4-hydrogen")
            self.assertEqual(body["models"]["carbon"], "gemini-4-carbon")

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/run",
            data=json.dumps({"task": "Build JWT auth", "demo_mode": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            self.assertEqual(resp.status, 200)
            stream_text = resp.read().decode("utf-8")
            self.assertIn("event: neon_done", stream_text)
            self.assertIn("event: worker_done", stream_text)
            self.assertIn("event: carbon_review", stream_text)
            self.assertIn("event: complete", stream_text)


if __name__ == "__main__":
    unittest.main()
