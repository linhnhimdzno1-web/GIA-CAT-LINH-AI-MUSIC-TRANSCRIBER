"""ACE-Step cover-mode adapter for the experimental remake pipeline.

The adapter talks to a separately launched local ACE-Step HTTP server. It does
not install model weights, call a hosted service, or silently alter the source.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


class RemakeProviderError(RuntimeError):
    """Raised when the local remake provider cannot complete a request."""


@dataclass(frozen=True)
class ACECoverRequest:
    """Conservative source-conditioned cover settings."""

    prompt: str
    bpm: int | None = None
    key_scale: str = ""
    time_signature: str = ""
    duration_seconds: float | None = None
    seed: int = 20261210
    model: str = "acestep-v15-turbo"
    cover_strength: float = 1.0
    inference_steps: int = 8

    def __post_init__(self) -> None:
        if not self.prompt.strip():
            raise ValueError("prompt must not be empty")
        if self.bpm is not None and not 30 <= self.bpm <= 300:
            raise ValueError("bpm must be between 30 and 300")
        if self.duration_seconds is not None and not 10 <= self.duration_seconds <= 600:
            raise ValueError("duration_seconds must be between 10 and 600")
        if not 0.0 <= self.cover_strength <= 1.0:
            raise ValueError("cover_strength must be between 0 and 1")
        if not 1 <= self.inference_steps <= 20:
            raise ValueError("Turbo inference_steps must be between 1 and 20")


@dataclass(frozen=True)
class ACECoverResult:
    task_id: str
    output_path: str
    manifest_path: str
    model: str
    seed: int


class ACEStepCoverProvider:
    """Submit a local-audio cover task to ACE-Step's documented HTTP API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8001",
        api_key: str | None = None,
        request_timeout: float = 60.0,
        poll_interval: float = 3.0,
        task_timeout: float = 7200.0,
        opener: Callable[..., Any] = urlopen,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.api_key = api_key or os.getenv("ACESTEP_API_KEY")
        self.request_timeout = request_timeout
        self.poll_interval = poll_interval
        self.task_timeout = task_timeout
        self._opener = opener
        self._sleep = sleeper

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _open(self, request: Request) -> bytes:
        try:
            with self._opener(request, timeout=self.request_timeout) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            raise RemakeProviderError(f"ACE-Step request failed: {exc}") from exc

    @staticmethod
    def _unwrap(payload: dict[str, Any]) -> Any:
        if payload.get("code", 200) != 200:
            raise RemakeProviderError(str(payload.get("error") or "ACE-Step API error"))
        if payload.get("error"):
            raise RemakeProviderError(str(payload["error"]))
        return payload.get("data")

    def _post_json(self, endpoint: str, body: dict[str, Any]) -> Any:
        data = json.dumps(body).encode("utf-8")
        request = Request(
            urljoin(self.base_url, endpoint),
            data=data,
            headers=self._headers("application/json"),
            method="POST",
        )
        try:
            payload = json.loads(self._open(request))
        except json.JSONDecodeError as exc:
            raise RemakeProviderError("ACE-Step returned invalid JSON") from exc
        return self._unwrap(payload)

    def _post_cover(self, source: Path, settings: ACECoverRequest) -> str:
        boundary = f"----GCLRemake{uuid.uuid4().hex}"
        chunks: list[bytes] = []

        def add_field(name: str, value: Any) -> None:
            chunks.extend(
                [
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    str(value).encode("utf-8"),
                    b"\r\n",
                ]
            )

        fields: dict[str, Any] = {
            "task_type": "cover",
            "prompt": settings.prompt,
            "model": settings.model,
            "audio_format": "wav",
            "audio_cover_strength": settings.cover_strength,
            "inference_steps": settings.inference_steps,
            "seed": settings.seed,
            "use_random_seed": "false",
            "thinking": "false",
        }
        if settings.bpm is not None:
            fields["bpm"] = settings.bpm
        if settings.key_scale:
            fields["key_scale"] = settings.key_scale
        if settings.time_signature:
            fields["time_signature"] = settings.time_signature
        if settings.duration_seconds is not None:
            fields["audio_duration"] = settings.duration_seconds

        for name, value in fields.items():
            add_field(name, value)

        mime = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
        chunks.extend(
            [
                f"--{boundary}\r\n".encode(),
                (
                    f'Content-Disposition: form-data; name="src_audio"; '
                    f'filename="{source.name}"\r\n'
                ).encode(),
                f"Content-Type: {mime}\r\n\r\n".encode(),
                source.read_bytes(),
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        request = Request(
            urljoin(self.base_url, "release_task"),
            data=b"".join(chunks),
            headers=self._headers(f"multipart/form-data; boundary={boundary}"),
            method="POST",
        )
        try:
            payload = json.loads(self._open(request))
        except json.JSONDecodeError as exc:
            raise RemakeProviderError("ACE-Step returned invalid task JSON") from exc
        data = self._unwrap(payload)
        task_id = data.get("task_id") if isinstance(data, dict) else None
        if not task_id:
            raise RemakeProviderError("ACE-Step did not return a task_id")
        return str(task_id)

    def _wait_for_result(self, task_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.task_timeout
        while time.monotonic() < deadline:
            data = self._post_json("query_result", {"task_id_list": [task_id]})
            if not isinstance(data, list) or not data:
                raise RemakeProviderError("ACE-Step returned an empty task status")
            task = data[0]
            status = int(task.get("status", 0))
            if status == 2:
                raise RemakeProviderError(
                    f"ACE-Step generation failed: {task.get('error') or task.get('result')}"
                )
            if status == 1:
                raw_result = task.get("result", "[]")
                try:
                    parsed = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
                except json.JSONDecodeError as exc:
                    raise RemakeProviderError("ACE-Step returned malformed result JSON") from exc
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                    if parsed[0].get("status", 1) == 2:
                        raise RemakeProviderError("ACE-Step result reports generation failure")
                    return parsed[0]
                if isinstance(parsed, dict):
                    return parsed
                raise RemakeProviderError("ACE-Step completed without an audio file result")
            self._sleep(self.poll_interval)
        raise RemakeProviderError(
            f"ACE-Step task {task_id} exceeded {self.task_timeout:.0f}s timeout"
        )

    def create_cover(
        self,
        source_audio: str | Path,
        output_path: str | Path,
        settings: ACECoverRequest,
    ) -> ACECoverResult:
        """Generate a source-conditioned cover and write a provenance manifest."""
        source = Path(source_audio)
        output = Path(output_path)
        if not source.is_file():
            raise FileNotFoundError(source)
        if source.resolve() == output.resolve():
            raise ValueError("output_path must not overwrite the original source")

        task_id = self._post_cover(source, settings)
        result = self._wait_for_result(task_id)
        audio_url = result.get("file")
        if not audio_url:
            raise RemakeProviderError("ACE-Step result did not include an audio file URL")
        request = Request(
            urljoin(self.base_url, str(audio_url)),
            headers=self._headers(),
            method="GET",
        )
        audio_bytes = self._open(request)
        if not audio_bytes:
            raise RemakeProviderError("ACE-Step returned an empty audio file")

        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(audio_bytes)
        manifest_path = output.with_suffix(output.suffix + ".remake.json")
        manifest = {
            "provider": "ACE-Step local API",
            "task_id": task_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source_path": str(source),
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "output_path": str(output),
            "output_sha256": hashlib.sha256(audio_bytes).hexdigest(),
            "settings": asdict(settings),
            "provider_result": result,
            "warning": (
                "AI cover is a candidate, not ground truth. Run musical identity "
                "and lead-melody validation before transcription."
            ),
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return ACECoverResult(
            task_id=task_id,
            output_path=str(output),
            manifest_path=str(manifest_path),
            model=settings.model,
            seed=settings.seed,
        )
