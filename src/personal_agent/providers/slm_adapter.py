import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    ProxyHandler,
    Request,
    build_opener,
)

from ..routing.policy import ApprovalRequiredError, classify_privacy
from .base import ProviderRequest, ProviderResponse
from .mock_provider import MockProvider


DEFAULT_CONTEXT_SIZE = 2048
MAX_INPUT_BYTES = DEFAULT_CONTEXT_SIZE * 4
DEFAULT_MAX_TOKENS = 128
MAX_RESPONSE_BYTES = 1024 * 1024


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class SlmAdapter:
    """Optional local llama.cpp adapter; disabled and network-free by default."""

    local_only = True

    def __init__(
        self,
        *,
        enabled: bool = False,
        server_url: str | None = None,
        cli_path: str | Path | None = None,
        model_path: str | Path | None = None,
        context_size: int = DEFAULT_CONTEXT_SIZE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        timeout: float = 120,
        fallback: MockProvider | None = None,
    ):
        if not 512 <= context_size <= 4096:
            raise ValueError("Context size must be between 512 and 4096 tokens")
        if not 1 <= max_tokens <= 256:
            raise ValueError("Maximum output must be between 1 and 256 tokens")
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        if server_url is not None:
            server_url = _validate_local_server_url(server_url)
        if server_url is not None and cli_path is not None:
            raise ValueError("Configure either a server URL or llama-cli, not both")

        self.enabled = enabled
        self.server_url = server_url
        self.cli_path = Path(cli_path).expanduser() if cli_path is not None else None
        self.model_path = Path(model_path).expanduser() if model_path is not None else None
        self.context_size = context_size
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.fallback = fallback or MockProvider()

    def execute(self, request: ProviderRequest) -> ProviderResponse:
        if request.capability != "summarize":
            return ProviderResponse(
                success=False,
                text="",
                error="unsupported local SLM capability",
            )
        classification = classify_privacy(request.text)
        if classification.privacy_class != "public" and not request.approved:
            raise ApprovalRequiredError(
                "Local model processing requires explicit approval."
            )
        if len(request.text.encode("utf-8")) > min(
            MAX_INPUT_BYTES,
            self.context_size * 4,
        ):
            return self._fallback(request, "input exceeds the configured small context")
        if not self.enabled:
            return self._fallback(request, "local SLM is disabled")

        if self.server_url is not None:
            return self._execute_server(request)
        if self.cli_path is not None and self.model_path is not None:
            return self._execute_cli(request)
        return self._fallback(request, "local model is not configured or loaded")

    def _execute_server(self, request: ProviderRequest) -> ProviderResponse:
        if self.server_url is None:
            return self._fallback(request, "local server is not configured")
        endpoint = self.server_url.rstrip("/")
        if not endpoint.endswith("/completion"):
            endpoint += "/completion"
        body = json.dumps(
            {
                "prompt": "Summarize this text concisely. Do not add facts.\n\n"
                + request.text,
                "temperature": 0,
                "n_predict": self.max_tokens,
            }
        ).encode("utf-8")
        http_request = Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        opener = build_opener(ProxyHandler({}), _RejectRedirects)
        try:
            with opener.open(http_request, timeout=self.timeout) as response:
                response_body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(response_body) > MAX_RESPONSE_BYTES:
                return self._fallback(request, "local server response was oversized")
            decoded = json.loads(response_body.decode("utf-8"))
            generated = _server_text(decoded)
            if not generated:
                return self._fallback(request, "local server response was malformed")
            return ProviderResponse(success=True, text=generated)
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            ValueError,
        ):
            return self._fallback(request, "local server is unavailable")

    def _execute_cli(self, request: ProviderRequest) -> ProviderResponse:
        if self.cli_path is None or self.model_path is None:
            return self._fallback(request, "llama-cli or model is not configured")
        executable = _resolve_executable(self.cli_path)
        model = self.model_path.resolve()
        if (
            executable is None
            or not model.is_file()
            or model.suffix.casefold() != ".gguf"
        ):
            return self._fallback(request, "llama-cli or local GGUF model is unavailable")

        prompt = (
            "Summarize this text concisely. Do not add facts.\n\n" + request.text
        )
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix="pda-slm-prompt-",
                suffix=".txt",
                delete=False,
            ) as temporary:
                temporary.write(prompt)
                temporary_path = Path(temporary.name)

            command = [
                str(executable),
                "-m",
                str(model),
                "-f",
                str(temporary_path),
                "-c",
                str(self.context_size),
                "-n",
                str(self.max_tokens),
                "--no-display-prompt",
                "--no-show-timings",
                "--log-disable",
                "--offline",
            ]
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            if completed.returncode != 0 or not completed.stdout.strip():
                return self._fallback(request, "local llama-cli did not complete")
            return ProviderResponse(success=True, text=completed.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            return self._fallback(request, "local llama-cli is unavailable")
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _fallback(self, request: ProviderRequest, reason: str) -> ProviderResponse:
        mock = self.fallback.execute(request)
        return ProviderResponse(
            success=mock.success,
            text=f"[deterministic mock fallback: {reason}] {mock.text}",
            error=mock.error,
        )


def _validate_local_server_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/", "/completion"}
    ):
        raise ValueError("llama-server must be an HTTP loopback URL without credentials")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("llama-server URL has an invalid port") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("llama-server port is invalid")
    return value.rstrip("/")


def _resolve_executable(path: Path) -> Path | None:
    if path.is_absolute() or path.parent != Path("."):
        candidate = path.resolve()
        return candidate if candidate.is_file() and candidate.stat().st_mode & 0o111 else None
    located = shutil.which(str(path))
    return Path(located).resolve() if located else None


def _server_text(response: Any) -> str:
    if not isinstance(response, dict):
        return ""
    content = response.get("content")
    return content.strip() if isinstance(content, str) else ""
