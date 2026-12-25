import json
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.providers.base import ProviderRequest
from personal_agent.providers.slm_adapter import (
    DEFAULT_CONTEXT_SIZE,
    SlmAdapter,
)
from personal_agent.routing.policy import ApprovalRequiredError
from personal_agent.routing.registry import CapabilityRegistry, MOCK_SUMMARIZE
from personal_agent.routing.router import CapabilityRouter


class _LocalLlamaHandler(BaseHTTPRequestHandler):
    requests = []
    redirect = False

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        payload = json.loads(self.rfile.read(length))
        self.server.requests.append(payload)
        if self.server.redirect:
            self.send_response(302)
            self.send_header("Location", "http://example.com/")
            self.end_headers()
            return
        response = json.dumps(
            {"content": "local summary"}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, _format, *_args):
        return


class SlmAdapterTest(unittest.TestCase):
    def start_local_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _LocalLlamaHandler)
        server.requests = []
        server.redirect = False
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        return server, f"http://127.0.0.1:{server.server_port}"

    def test_disabled_by_default_uses_labeled_deterministic_fallback(self) -> None:
        adapter = SlmAdapter()
        response = adapter.execute(
            ProviderRequest("summarize", "[public] local test text", "personal")
        )

        self.assertTrue(response.success)
        self.assertIn("[deterministic mock fallback: local SLM is disabled]", response.text)
        self.assertIn("local test text", response.text)
        self.assertEqual(adapter.context_size, DEFAULT_CONTEXT_SIZE)
        self.assertEqual(adapter.context_size, 2048)

    def test_nonpublic_data_requires_approval_even_when_disabled(self) -> None:
        adapter = SlmAdapter()
        with self.assertRaises(ApprovalRequiredError):
            adapter.execute(
                ProviderRequest("summarize", "ordinary text", "personal")
            )

    def test_external_or_credentialed_server_url_is_rejected(self) -> None:
        for url in (
            "https://127.0.0.1:8080",
            "http://example.com:8080",
            "http://user:secret@127.0.0.1:8080",
            "http://127.0.0.1:8080/?proxy=1",
        ):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "loopback"):
                    SlmAdapter(server_url=url)

    def test_loopback_server_request_is_small_local_and_approved(self) -> None:
        server, server_url = self.start_local_server()
        adapter = SlmAdapter(enabled=True, server_url=server_url)
        response = adapter.execute(
            ProviderRequest(
                "summarize",
                "ordinary local text",
                "personal",
                approved=True,
            )
        )

        self.assertEqual(response.text, "local summary")
        self.assertEqual(len(server.requests), 1)
        payload = server.requests[0]
        self.assertEqual(payload["n_predict"], 128)
        self.assertEqual(payload["temperature"], 0)
        self.assertIn("ordinary local text", payload["prompt"])

    def test_sensitive_text_requires_approval_and_stays_on_loopback(self) -> None:
        server, server_url = self.start_local_server()
        adapter = SlmAdapter(enabled=True, server_url=server_url)
        request = ProviderRequest(
            "summarize",
            "My passport number is private",
            "personal",
            approved=False,
        )
        with self.assertRaises(ApprovalRequiredError):
            adapter.execute(request)
        self.assertEqual(server.requests, [])

        response = adapter.execute(replace(request, approved=True))
        self.assertEqual(response.text, "local summary")
        self.assertEqual(len(server.requests), 1)

    def test_offline_server_and_redirect_fall_back_without_remote_follow(self) -> None:
        unavailable = SlmAdapter(
            enabled=True,
            server_url="http://127.0.0.1:1",
            timeout=0.2,
        )
        response = unavailable.execute(
            ProviderRequest("summarize", "[public] offline", "personal")
        )
        self.assertIn("local server is unavailable", response.text)

        server, server_url = self.start_local_server()
        server.redirect = True
        redirect_adapter = SlmAdapter(
            enabled=True,
            server_url=server_url,
            timeout=1,
        )
        redirected = redirect_adapter.execute(
            ProviderRequest("summarize", "[public] redirect test", "personal")
        )
        self.assertIn("local server is unavailable", redirected.text)
        self.assertEqual(len(server.requests), 1)

    def test_local_cli_uses_only_offline_fixed_flags_and_a_temporary_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            model = root / "tiny.gguf"
            model.write_bytes(b"test-only placeholder; not a GGUF model")
            cli = root / "fake-llama-cli"
            cli.write_text(
                f"#!{sys.executable}\n"
                "import pathlib, sys\n"
                "args = sys.argv[1:]\n"
                "assert '--offline' in args\n"
                "assert args[args.index('-c') + 1] == '2048'\n"
                "prompt = pathlib.Path(args[args.index('-f') + 1]).read_text()\n"
                "assert 'ordinary input' in prompt\n"
                "print('local cli summary')\n",
                encoding="utf-8",
            )
            cli.chmod(0o700)

            adapter = SlmAdapter(
                enabled=True,
                cli_path=cli,
                model_path=model,
            )
            response = adapter.execute(
                ProviderRequest(
                    "summarize",
                    "ordinary input",
                    "personal",
                    approved=True,
                )
            )

        self.assertEqual(response.text, "local cli summary")

    def test_router_passes_approval_only_to_local_provider(self) -> None:
        capability = replace(MOCK_SUMMARIZE, enabled=True, provider="local-slm")
        router = CapabilityRouter(
            CapabilityRegistry((capability,)),
            SlmAdapter(),
        )
        with self.assertRaises(ApprovalRequiredError):
            router.route(
                "summarize",
                "confidential local note",
                "personal",
            )
        response = router.route(
            "summarize",
            "confidential local note",
            "personal",
            approved=True,
        )
        self.assertIn("deterministic mock fallback", response.text)


if __name__ == "__main__":
    unittest.main()
