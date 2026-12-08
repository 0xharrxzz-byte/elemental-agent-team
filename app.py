"""Mobile-first Web Server for Elemental Agent Team (Neon -> Hydrogen -> Carbon).

Run with:
    python3 app.py

Environment variables:
    PORT            Server port (default: 8080)
    HOST            Bind host (default: 0.0.0.0)
    GEMINI_API_KEY  Optional Gemini API key (can also be supplied per request or use Demo Mode)
"""

from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

from orchestrator import DEFAULT_MODELS, ElementalTeamOrchestrator, PipelineConfig

ROOT_DIR = Path(__file__).resolve().parent
STATIC_INDEX = ROOT_DIR / "static" / "index.html"


def _sse_frame(event: str, payload: Dict[str, Any]) -> bytes:
    data = json.dumps(payload, ensure_ascii=False)
    return f"event: {event}\ndata: {data}\n\n".encode("utf-8")


class ElementalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep server logs concise
        print(f"[http] {self.address_string()} - {fmt % args}")

    def _send_json(self, status: int, body: Dict[str, Any]) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            if not STATIC_INDEX.exists():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "UI file missing"})
                return
            html = STATIC_INDEX.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "has_env_api_key": bool(os.environ.get("GEMINI_API_KEY")),
                    "models": DEFAULT_MODELS,
                },
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            req_data = json.loads(raw_body.decode("utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON body: {exc}"})
            return

        task = (req_data.get("task") or "").strip()
        if not task:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Field 'task' is required."})
            return

        config = PipelineConfig(
            api_key=(req_data.get("api_key") or "").strip(),
            neon_model=(req_data.get("neon_model") or DEFAULT_MODELS["neon"]).strip(),
            hydrogen_model=(req_data.get("hydrogen_model") or DEFAULT_MODELS["hydrogen"]).strip(),
            carbon_model=(req_data.get("carbon_model") or DEFAULT_MODELS["carbon"]).strip(),
            max_workers=int(req_data.get("max_workers") or 3),
            max_rounds=int(req_data.get("max_rounds") or 2),
            demo_mode=bool(req_data.get("demo_mode", False)),
        )

        # Stream Server-Sent Events (SSE)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def emit(event: str, payload: Dict[str, Any]) -> None:
            self.wfile.write(_sse_frame(event, payload))
            self.wfile.flush()

        try:
            orchestrator = ElementalTeamOrchestrator(config=config)
            orchestrator.run(task=task, emit=emit)
        except Exception as exc:
            try:
                emit("error", {"message": str(exc)})
            except OSError:
                pass


def create_server(host: str = "0.0.0.0", port: int = 8080) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), ElementalHandler)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = create_server(host=host, port=port)
    print(f"Elemental Agent Team UI running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()
