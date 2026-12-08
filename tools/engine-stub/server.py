#!/usr/bin/env python3
"""TALBOT AI Engine Stub Server (Contract v1.1 vertical slice prototype).

Implements HTTP/1.1 + JSON over Windows Named Pipe (or Unix Domain Socket on POSIX)
for F1 (semantic_parse) only, supporting:
  - GET  /v1/capabilities
  - GET  /v1/models          (with `origin` badge field)
  - POST /v1/jobs/estimate   (local credit=0 quote hook)
  - POST /v1/jobs            (async job submission with BinaryRef scheme=file)
  - GET  /v1/jobs/{job_id}   (progress polling)
  - POST /v1/jobs/{job_id}/cancel
  - GET  /v1/jobs/{job_id}/result

Prototype only — intended to validate docs/ENGINE-CONTRACT.md v1.1.
"""

from __future__ import annotations

import argparse
import array
import ctypes
import datetime as dt
import json
import math
import os
import socket
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

CONTRACT_VERSION = "1.1"
SUPPORTED_MAJOR = 1

MODELS = [
    {
        "model_id": "talbot.f1.sam21.stub",
        "version": "1.0.0",
        "available_versions": ["1.0.0"],
        "min_contract_version": "1.0",
        "origin": "talbot_local",
        "supported_tasks": ["semantic_parse"],
        "execution_targets": ["local"],
        "license_tag": "oss_redistributable",
        "redistributable": True,
        "credit_cost_class": "free_local",
        "capabilities": {
            "classes": ["hair", "sky", "person", "skin", "background"],
            "max_recommended_mp": 100,
        },
    }
]
MODELS_BY_ID = {m["model_id"]: m for m in MODELS}


class EngineState:
    def __init__(self, work_dir: Path, onnx_path: Path | None = None) -> None:
        self.work_dir = work_dir
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.onnx_path = onnx_path
        self.lock = threading.Lock()
        self.quotes: dict[str, dict[str, Any]] = {}
        self.jobs: dict[str, dict[str, Any]] = {}

    def error_resp(
        self,
        status_code: int,
        code: str,
        category: str,
        retryable: bool,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        return status_code, {
            "error": {
                "code": code,
                "category": category,
                "retryable": retryable,
                "message": message,
                "details": details or {},
            }
        }

    def handle_request(self, method: str, path: str, body: bytes) -> tuple[int, dict[str, Any]]:
        path = path.split("?", 1)[0]

        if method == "GET" and path == "/v1/capabilities":
            return 200, {
                "contract_version": CONTRACT_VERSION,
                "supported_contract_majors": [SUPPORTED_MAJOR],
                "supported_tasks": ["semantic_parse"],
                "binary_schemes": ["file"],
                "execution_target": "local",
                "engine_name": "talbot-engine-stub",
            }

        if method == "GET" and path == "/v1/models":
            return 200, {"models": MODELS}

        if method == "POST" and path == "/v1/jobs/estimate":
            try:
                req = json.loads(body.decode("utf-8")) if body else {}
            except Exception as exc:
                return self.error_resp(400, "INVALID_INPUT", "client", False, f"Invalid JSON: {exc}")

            model_id = req.get("model_id", "")
            task_type = req.get("task_type", "")
            if task_type != "semantic_parse":
                return self.error_resp(
                    400, "INVALID_INPUT", "client", False,
                    f"Unsupported task_type '{task_type}' (slice supports semantic_parse only)",
                    {"task_type": task_type},
                )
            if model_id not in MODELS_BY_ID:
                return self.error_resp(
                    404, "MODEL_NOT_INSTALLED", "model", True,
                    f"Model '{model_id}' is not installed in local engine stub.",
                    {"model_id": model_id, "available_models": list(MODELS_BY_ID.keys())},
                )

            quote_id = f"q_{uuid.uuid4().hex[:12]}"
            expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5)).isoformat()
            quote = {
                "quote_id": quote_id,
                "expires_at": expires,
                "execution_target": "local",
                "estimated_credits": 0,
                "current_balance": 0,
                "currency_unit": "credits",
                "requires_user_consent": False,
            }
            with self.lock:
                self.quotes[quote_id] = quote
            return 200, quote

        if method == "POST" and path == "/v1/jobs":
            try:
                req = json.loads(body.decode("utf-8")) if body else {}
            except Exception as exc:
                return self.error_resp(400, "INVALID_INPUT", "client", False, f"Invalid JSON: {exc}")

            cver = str(req.get("contract_version", "1.1"))
            try:
                major = int(cver.split(".", 1)[0])
            except ValueError:
                return self.error_resp(400, "UNSUPPORTED_CONTRACT", "client", False, f"Malformed contract_version: {cver}")
            if major != SUPPORTED_MAJOR:
                return self.error_resp(
                    400, "UNSUPPORTED_CONTRACT", "client", False,
                    f"Unsupported contract major version: {cver} (expected {SUPPORTED_MAJOR}.x)",
                    {"requested": cver, "supported_major": SUPPORTED_MAJOR},
                )

            task_type = req.get("task_type", "")
            if task_type != "semantic_parse":
                return self.error_resp(400, "INVALID_INPUT", "client", False, f"Unsupported task_type: {task_type}")

            model_id = req.get("model_id", "")
            if model_id not in MODELS_BY_ID:
                return self.error_resp(
                    404, "MODEL_NOT_INSTALLED", "model", True,
                    f"Model '{model_id}' is not installed.",
                    {"model_id": model_id},
                )

            inp = req.get("input") or {}
            img_meta = inp.get("image") or {}
            data_ref = img_meta.get("data") or {}
            if data_ref.get("scheme") != "file" or not data_ref.get("path"):
                return self.error_resp(
                    400, "INVALID_INPUT", "client", False,
                    "input.image.data must specify scheme='file' and non-empty path.",
                )
            src_path = Path(data_ref["path"])
            if not src_path.exists():
                return self.error_resp(
                    400, "INVALID_INPUT", "client", False,
                    f"Input binary file not found: {src_path}",
                )

            width = int(img_meta.get("width", 0))
            height = int(img_meta.get("height", 0))
            if width <= 0 or height <= 0:
                return self.error_resp(400, "INVALID_INPUT", "client", False, "width and height must be > 0.")

            params = req.get("params") or {}
            classes = params.get("classes") or ["hair"]
            if not isinstance(classes, list) or not classes:
                return self.error_resp(400, "INVALID_INPUT", "client", False, "params.classes must be a non-empty list.")

            job_id = f"job_{uuid.uuid4().hex[:12]}"
            job_rec = {
                "job_id": job_id,
                "contract_version": CONTRACT_VERSION,
                "task_type": task_type,
                "model_id": model_id,
                "model_version": MODELS_BY_ID[model_id]["version"],
                "status": "queued",
                "progress": 0.0,
                "stage": "queued",
                "cancelled": False,
                "result": None,
                "error": None,
            }
            with self.lock:
                self.jobs[job_id] = job_rec

            t = threading.Thread(
                target=self._run_f1_worker,
                args=(job_id, src_path, width, height, img_meta, classes),
                daemon=True,
            )
            t.start()
            return 202, {"job_id": job_id, "status": "queued", "poll_after_ms": 50}

        if method == "GET" and path.startswith("/v1/jobs/") and not path.endswith("/result"):
            job_id = path[len("/v1/jobs/"):].strip("/")
            with self.lock:
                job = self.jobs.get(job_id)
                if not job:
                    return self.error_resp(404, "INVALID_INPUT", "client", False, f"Unknown job_id: {job_id}")
                resp = {
                    "job_id": job["job_id"],
                    "status": job["status"],
                    "progress": job["progress"],
                    "stage": job["stage"],
                }
                if job["error"]:
                    resp["error"] = job["error"]
            return 200, resp

        if method == "POST" and path.startswith("/v1/jobs/") and path.endswith("/cancel"):
            job_id = path[len("/v1/jobs/"):-len("/cancel")].strip("/")
            with self.lock:
                job = self.jobs.get(job_id)
                if not job:
                    return self.error_resp(404, "INVALID_INPUT", "client", False, f"Unknown job_id: {job_id}")
                job["cancelled"] = True
                if job["status"] in ("queued", "running"):
                    job["status"] = "cancelled"
                    job["stage"] = "cancelled"
            return 200, {"job_id": job_id, "status": "cancelled"}

        if method == "GET" and path.startswith("/v1/jobs/") and path.endswith("/result"):
            job_id = path[len("/v1/jobs/"):-len("/result")].strip("/")
            with self.lock:
                job = self.jobs.get(job_id)
                if not job:
                    return self.error_resp(404, "INVALID_INPUT", "client", False, f"Unknown job_id: {job_id}")
                if job["status"] != "succeeded":
                    return self.error_resp(
                        409, "INVALID_INPUT", "client", True,
                        f"Job {job_id} is not ready (status={job['status']}).",
                    )
                return 200, job["result"]

        return self.error_resp(404, "INVALID_INPUT", "client", False, f"Route not found: {method} {path}")

    def _run_f1_worker(
        self,
        job_id: str,
        src_path: Path,
        width: int,
        height: int,
        img_meta: dict[str, Any],
        classes: list[str],
    ) -> None:
        t0 = time.perf_counter()
        with self.lock:
            self.jobs[job_id]["status"] = "running"
            self.jobs[job_id]["progress"] = 0.2
            self.jobs[job_id]["stage"] = "loading_input"

        try:
            expected_bytes = width * height * 3 * 4  # f32_rgb
            raw_size = src_path.stat().st_size
            if raw_size < expected_bytes:
                raise ValueError(f"Input binary too small: {raw_size} < expected {expected_bytes} bytes for {width}x{height} f32_rgb")

            with self.lock:
                if self.jobs[job_id]["cancelled"]:
                    return
                self.jobs[job_id]["progress"] = 0.6
                self.jobs[job_id]["stage"] = "inference_fallback_rect"

            # Generate centered feathered rectangle f32 mask in [0.0, 1.0]
            # (Fallback mask for contract validation when ONNX weights are absent)
            outputs = []
            x0, x1 = int(width * 0.25), int(width * 0.75)
            y0, y1 = int(height * 0.25), int(height * 0.75)
            feather = max(2, min(width, height) // 32)

            for cls_name in classes:
                buf = array.array("f", [0.0]) * (width * height)
                for y in range(y0, y1):
                    dy = min(y - y0, y1 - 1 - y)
                    wy = 1.0 if dy >= feather else (dy + 1) / float(feather + 1)
                    row_off = y * width
                    for x in range(x0, x1):
                        dx = min(x - x0, x1 - 1 - x)
                        wx = 1.0 if dx >= feather else (dx + 1) / float(feather + 1)
                        buf[row_off + x] = min(wx, wy)

                mask_path = self.work_dir / f"{job_id}_{cls_name}_mask.f32"
                mask_bytes = buf.tobytes()
                mask_path.write_bytes(mask_bytes)

                outputs.append({
                    "class": cls_name,
                    "confidence": 0.95,
                    "mask": {
                        "width": width,
                        "height": height,
                        "format": "f32",
                        "edge_kind": "soft_alpha",
                        "recommended_feather_px": 0,
                        "data": {
                            "scheme": "file",
                            "path": str(mask_path),
                            "byte_size": len(mask_bytes),
                        },
                    },
                })

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            result = {
                "job_id": job_id,
                "contract_version": CONTRACT_VERSION,
                "task_type": "semantic_parse",
                "status": "succeeded",
                "outputs": outputs,
                "metrics": {
                    "elapsed_ms": elapsed_ms,
                    "device": "cpu_stub_fallback",
                    "model_version": self.jobs[job_id]["model_version"],
                    "credits_charged": 0,
                },
                "warnings": [],
            }
            with self.lock:
                if not self.jobs[job_id]["cancelled"]:
                    self.jobs[job_id]["status"] = "succeeded"
                    self.jobs[job_id]["progress"] = 1.0
                    self.jobs[job_id]["stage"] = "done"
                    self.jobs[job_id]["result"] = result
        except Exception as exc:
            with self.lock:
                self.jobs[job_id]["status"] = "failed"
                self.jobs[job_id]["stage"] = "error"
                self.jobs[job_id]["error"] = {
                    "code": "INVALID_INPUT",
                    "category": "client",
                    "retryable": False,
                    "message": str(exc),
                    "details": {},
                }


HTTP_REASONS = {
    200: "OK",
    202: "Accepted",
    400: "Bad Request",
    404: "Not Found",
    409: "Conflict",
    500: "Internal Server Error",
}


def parse_http_request(raw: bytes) -> tuple[str, str, bytes]:
    header_end = raw.find(b"\r\n\r\n")
    if header_end == -1:
        raise ValueError("Incomplete HTTP headers")
    header_lines = raw[:header_end].decode("iso-8859-1").split("\r\n")
    req_line = header_lines[0].split(" ")
    method, path = req_line[0].upper(), req_line[1]
    body = raw[header_end + 4:]
    return method, path, body


def build_http_response(status_code: int, payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    reason = HTTP_REASONS.get(status_code, "OK")
    headers = (
        f"HTTP/1.1 {status_code} {reason}\r\n"
        f"Content-Type: application/json; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode("iso-8859-1")
    return headers + body


def serve_windows_named_pipe(pipe_name: str, state: EngineState, max_requests: int) -> None:
    kernel32 = ctypes.windll.kernel32
    PIPE_ACCESS_DUPLEX = 0x00000003
    PIPE_TYPE_BYTE = 0x00000000
    PIPE_READMODE_BYTE = 0x00000000
    PIPE_WAIT = 0x00000000
    PIPE_UNLIMITED_INSTANCES = 255
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
    ERROR_PIPE_CONNECTED = 535

    kernel32.CreateNamedPipeW.restype = ctypes.c_void_p
    kernel32.CreateNamedPipeW.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    kernel32.ConnectNamedPipe.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.ReadFile.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
    ]
    kernel32.WriteFile.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
    ]
    kernel32.FlushFileBuffers.argtypes = [ctypes.c_void_p]
    kernel32.DisconnectNamedPipe.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    print(f"[talbot-engine-stub] Listening on Windows Named Pipe: {pipe_name}", flush=True)
    served = 0
    while max_requests <= 0 or served < max_requests:
        hpipe = kernel32.CreateNamedPipeW(
            pipe_name,
            PIPE_ACCESS_DUPLEX,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
            PIPE_UNLIMITED_INSTANCES,
            65536,
            65536,
            0,
            None,
        )
        if hpipe == INVALID_HANDLE_VALUE:
            raise OSError(f"CreateNamedPipeW failed: err={ctypes.get_last_error()}")

        connected = kernel32.ConnectNamedPipe(hpipe, None)
        if not connected and ctypes.GetLastError() != ERROR_PIPE_CONNECTED:
            kernel32.CloseHandle(hpipe)
            continue

        try:
            buf = bytearray()
            content_length: int | None = None
            header_end = -1
            chunk = ctypes.create_string_buffer(8192)
            nread = ctypes.c_uint32(0)

            while True:
                ok = kernel32.ReadFile(hpipe, chunk, 8192, ctypes.byref(nread), None)
                if not ok or nread.value == 0:
                    break
                buf.extend(chunk.raw[: nread.value])
                if header_end == -1:
                    header_end = buf.find(b"\r\n\r\n")
                    if header_end != -1:
                        hdr_text = bytes(buf[:header_end]).decode("iso-8859-1")
                        content_length = 0
                        for line in hdr_text.split("\r\n")[1:]:
                            if line.lower().startswith("content-length:"):
                                content_length = int(line.split(":", 1)[1].strip())
                if header_end != -1 and content_length is not None:
                    if len(buf) - (header_end + 4) >= content_length:
                        break

            method, path, body = parse_http_request(bytes(buf))
            if content_length is not None:
                body = body[:content_length]
            code, payload = state.handle_request(method, path, body)
            resp_bytes = build_http_response(code, payload)

            written = ctypes.c_uint32(0)
            kernel32.WriteFile(hpipe, resp_bytes, len(resp_bytes), ctypes.byref(written), None)
            kernel32.FlushFileBuffers(hpipe)
            served += 1
        except Exception as exc:
            err_resp = build_http_response(500, {"error": {"code": "INVALID_INPUT", "category": "internal", "retryable": False, "message": str(exc), "details": {}}})
            written = ctypes.c_uint32(0)
            kernel32.WriteFile(hpipe, err_resp, len(err_resp), ctypes.byref(written), None)
            kernel32.FlushFileBuffers(hpipe)
        finally:
            kernel32.DisconnectNamedPipe(hpipe)
            kernel32.CloseHandle(hpipe)


def serve_unix_socket(sock_path: str, state: EngineState, max_requests: int) -> None:
    if os.path.exists(sock_path):
        os.unlink(sock_path)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(sock_path)
    srv.listen(8)
    print(f"[talbot-engine-stub] Listening on Unix Domain Socket: {sock_path}", flush=True)
    served = 0
    try:
        while max_requests <= 0 or served < max_requests:
            conn, _ = srv.accept()
            with conn:
                buf = bytearray()
                header_end = -1
                content_length = None
                while True:
                    data = conn.recv(8192)
                    if not data:
                        break
                    buf.extend(data)
                    if header_end == -1:
                        header_end = buf.find(b"\r\n\r\n")
                        if header_end != -1:
                            hdr_text = bytes(buf[:header_end]).decode("iso-8859-1")
                            content_length = 0
                            for line in hdr_text.split("\r\n")[1:]:
                                if line.lower().startswith("content-length:"):
                                    content_length = int(line.split(":", 1)[1].strip())
                    if header_end != -1 and content_length is not None:
                        if len(buf) - (header_end + 4) >= content_length:
                            break
                method, path, body = parse_http_request(bytes(buf))
                if content_length is not None:
                    body = body[:content_length]
                code, payload = state.handle_request(method, path, body)
                conn.sendall(build_http_response(code, payload))
                served += 1
    finally:
        srv.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="TALBOT AI Engine Stub Server (Contract v1.1 F1 vertical slice).")
    default_endpoint = r"\\.\pipe\talbot-engine-slice" if os.name == "nt" else "/tmp/talbot-engine-slice.sock"
    p.add_argument("--endpoint", default=default_endpoint, help=f"Named Pipe or Unix socket path (default: {default_endpoint})")
    p.add_argument("--work-dir", type=Path, default=Path(tempfile.gettempdir()) / "talbot-engine-stub", help="Directory for output mask BinaryRef files.")
    p.add_argument("--max-requests", type=int, default=0, help="Stop after N HTTP requests (0 = run forever).")
    args = p.parse_args(argv)

    state = EngineState(work_dir=args.work_dir)
    if os.name == "nt":
        serve_windows_named_pipe(args.endpoint, state, args.max_requests)
    else:
        serve_unix_socket(args.endpoint, state, args.max_requests)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
