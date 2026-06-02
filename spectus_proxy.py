#!/usr/bin/env python3
"""Local CORS proxy for the public SpecTUS prediction service.

The browser app calls this local endpoint:
    POST http://127.0.0.1:8787/predict

The proxy submits the spectrum to the real SpecTUS demo API described in
https://github.com/ljocha/spectus-demo and polls until predictions are ready.
"""

from __future__ import annotations

import json
import os
import time
import traceback
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HOST = "127.0.0.1"
PORT = 8787
SPECTUS_API = "https://spectus-demo.dyn.cloud.e-infra.cz/predictions"
POLL_SECONDS = 5
MAX_WAIT_SECONDS = 180
APP_FILE = "ei-spectrum-interpreter.html"


class Handler(BaseHTTPRequestHandler):
    server_version = "SpecTUSProxy/1.0"

    def do_OPTIONS(self) -> None:
        self._send_json({"ok": True})

    def do_GET(self) -> None:
        if self.path in ("/", "/predict"):
            self._send_app()
            return
        if self.path == "/health":
            self._send_json({"ok": True, "service": "SpecTUS proxy", "api": SPECTUS_API})
            return
        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        if self.path != "/predict":
            self._send_json({"error": "Not found"}, status=404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            mz, intensity = self._coerce_spectrum(payload)
            num_candidates = int(payload.get("num_candidates") or payload.get("top_k") or 10)
            num_candidates = max(1, min(25, num_candidates))
            result = self._run_spectus(mz, intensity, num_candidates)
            self._send_json(result)
        except Exception as exc:  # noqa: BLE001 - report cleanly to UI
            with open("spectus_proxy_error.log", "a", encoding="utf-8") as log:
                log.write(traceback.format_exc())
                log.write("\n")
            self._send_json({"error": str(exc)}, status=500)

    def _coerce_spectrum(self, payload: dict) -> tuple[list[float], list[float]]:
        if "peaks" in payload:
            pairs = payload["peaks"]
            mz = [float(pair[0]) for pair in pairs]
            intensity = [float(pair[1]) for pair in pairs]
        else:
            mz = [float(value) for value in payload.get("mz", [])]
            intensity = [float(value) for value in payload.get("intensity", [])]

        if not mz or len(mz) != len(intensity):
            raise ValueError("Provide mz and intensity arrays of equal length.")
        if any(value <= 0 for value in mz) or any(value < 0 for value in intensity):
            raise ValueError("m/z values must be positive and intensities must be non-negative.")
        return mz, intensity

    def _run_spectus(self, mz: list[float], intensity: list[float], num_candidates: int) -> dict:
        submit = self._request_json(
            SPECTUS_API,
            method="POST",
            payload={"mz": mz, "intensity": intensity, "num_candidates": num_candidates},
            expected=(200, 201, 202),
        )
        job_id = submit.get("id")
        if not job_id:
            raise RuntimeError(f"SpecTUS did not return a job id: {submit}")

        deadline = time.time() + MAX_WAIT_SECONDS
        while time.time() < deadline:
            status = self._request_json(f"{SPECTUS_API}/{job_id}", method="GET", expected=(200,))
            state = status.get("status")
            if state == "completed":
                raw_result = status.get("result") or {}
                candidates = [
                    {"smiles": smiles, "confidence": confidence}
                    for smiles, confidence in sorted(raw_result.items(), key=lambda item: item[1], reverse=True)
                ]
                return {
                    "model": "SpecTUS",
                    "source": "https://github.com/ljocha/spectus-demo",
                    "job_id": job_id,
                    "status": "completed",
                    "candidates": candidates,
                }
            if state == "failed":
                raise RuntimeError(f"SpecTUS job failed: {status}")
            time.sleep(POLL_SECONDS)

        raise TimeoutError(f"SpecTUS job {job_id} did not complete within {MAX_WAIT_SECONDS} seconds.")

    def _request_json(self, url: str, method: str, expected: tuple[int, ...], payload: dict | None = None) -> dict:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                body = response.read().decode("utf-8")
                if response.status not in expected:
                    raise RuntimeError(f"HTTP {response.status}: {body}")
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code}: {body}") from exc

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_app(self) -> None:
        if not os.path.exists(APP_FILE):
            self._send_json({"error": f"{APP_FILE} not found"}, status=404)
            return
        with open(APP_FILE, "rb") as app:
            body = app.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
