import json
import pathlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from ai import providers  # noqa: E402
from pipeline import review  # noqa: E402

S = pathlib.Path(__file__).parent / "samples"
CODE = (S / "many_errors.py").read_text(encoding="utf-8")


class Fake(BaseHTTPRequestHandler):
    log = []
    mode = "ok"

    def log_message(self, *a):
        pass

    def _send(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        Fake.log.append(("GET", self.path, {k.lower(): v for k, v in self.headers.items()}, None))
        self._send(200, {"data": [{"id": "grok-4"}, {"id": "text-embedding-3"}, {"id": "models/gemini-2.5-flash"}]})

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.log.append(("POST", self.path, {k.lower(): v for k, v in self.headers.items()}, payload))
        if Fake.mode == "401":
            return self._send(401, {"error": {"message": "Incorrect API key provided: sk-SECRET123"}})
        if Fake.mode == "no-json-mode" and "response_format" in payload:
            return self._send(400, {"error": {"message": "response_format not supported"}})
        system = payload.get("system") or payload["messages"][0]["content"]
        if "chasseur de bugs" in system:
            out = {"issues": [{"line": 5, "severity": "avertissement", "message": "Valeur douteuse trouvée par l'IA"},
                              {"line": 999, "severity": "critique", "message": "ligne inexistante"}]}
        else:
            out = {"summary": "Résumé IA", "explanation": "Explication IA",
                   "recommendations": [{"line": 4, "severity": "suggestion", "problem": "p", "reason": "r",
                                        "benefit": "b", "caution": "c"}],
                   "improved_code": None, "changes": ""}
        text = json.dumps(out)
        if self.path.endswith("/messages"):
            self._send(200, {"content": [{"type": "text", "text": text}]})
        else:
            self._send(200, {"choices": [{"message": {"content": text}}]})


@pytest.fixture()
def server():
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Fake.log, Fake.mode = [], "ok"
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_detect_provider_from_key_prefix():
    assert providers.detect_provider("xai-abc") == "xai"
    assert providers.detect_provider("AIzaSy123") == "gemini"
    assert providers.detect_provider("sk-ant-api03-x") == "anthropic"
    assert providers.detect_provider("gsk_abc") == "groq"
    assert providers.detect_provider("sk-or-v1-abc") == "openrouter"
    assert providers.detect_provider("sk-proj-abc") == "openai"
    assert providers.detect_provider("unknown") is None


def test_empty_key_means_ollama_and_custom_needs_url_and_model():
    assert providers.resolve("auto", "", ollama_host="http://127.0.0.1:1") is None  # unreachable -> local mode
    with pytest.raises(providers.AIError):
        providers.resolve("custom", "", "m", "")
    with pytest.raises(providers.AIError):
        providers.resolve("custom", "", "", "http://localhost:1234/v1")
    with pytest.raises(providers.AIError):
        providers.resolve("auto", "weird-key-format")


def test_any_openai_compatible_server_end_to_end(server):
    r = review(CODE, use_ai=True, provider="custom", model="my-model", base_url=server + "/v1", api_key="k")
    assert r["ai_used"] and r["engine"] == "Personnalisé (my-model)" and r["cloud"]
    assert r["summary"] == "Résumé IA"
    assert any(i.rule == "IA" and i.line == 5 for i in r["issues"])
    assert not any(i.line == 999 for i in r["issues"])           # invalid AI line numbers are dropped
    assert len(r["recommendations"]) >= len(r["issues"])          # every issue gets a recommendation
    post = [x for x in Fake.log if x[0] == "POST"][0]
    assert post[1] == "/v1/chat/completions" and post[2]["authorization"] == "Bearer k"
    assert post[3]["model"] == "my-model" and post[3]["response_format"] == {"type": "json_object"}


def test_grok_key_is_auto_detected(server, monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS["xai"], "base_url", server + "/v1")
    r = review("x = 1\nprint(y)\n", provider="auto", api_key="xai-test")
    assert r["engine"].startswith("xAI (Grok)") and r["ai_used"]
    assert Fake.log[0][2]["authorization"] == "Bearer xai-test"


def test_gemini_key_is_auto_detected(server, monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS["gemini"], "base_url", server + "/v1beta/openai")
    r = review("x = 1\nprint(y)\n", provider="auto", api_key="AIzaTest")
    assert r["engine"].startswith("Google Gemini") and r["ai_used"]
    assert Fake.log[0][1] == "/v1beta/openai/chat/completions"


def test_anthropic_request_shape(server, monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS["anthropic"], "base_url", server)
    r = review("x = 1\nprint(y)\n", provider="auto", api_key="sk-ant-test")
    assert r["ai_used"] and "Anthropic" in r["engine"]
    h, payload = Fake.log[0][2], Fake.log[0][3]
    assert h["x-api-key"] == "sk-ant-test" and h["anthropic-version"] and "system" in payload and Fake.log[0][1] == "/v1/messages"


def test_retry_when_model_rejects_json_mode(server):
    Fake.mode = "no-json-mode"
    r = review("x = 1\nprint(y)\n", provider="custom", model="m", base_url=server + "/v1")
    assert r["ai_used"]


def test_bad_key_falls_back_to_local_and_never_leaks_the_key(server):
    Fake.mode = "401"
    r = review("x = 1\nprint(y)\n", provider="custom", model="m", base_url=server + "/v1", api_key="sk-SECRET123")
    note = " ".join(r["notes"])
    assert not r["ai_used"] and "Clé API refusée" in note and "sk-SECRET123" not in note
    assert any(i.rule == "F821" for i in r["issues"])           # static results are never lost


def test_list_models_filters_non_chat_models(server):
    ids = providers.list_models("custom", "", server + "/v1")
    assert ids == ["gemini-2.5-flash", "grok-4"]
    with pytest.raises(providers.AIError):
        providers.list_models("openai", "")


def test_models_endpoint(server):
    import app as web
    c = web.app.test_client()
    d = c.post("/api/models", data={"provider": "custom", "base_url": server + "/v1"}).get_json()
    assert d["models"] == ["gemini-2.5-flash", "grok-4"] and d["error"] is None
    assert "xai" in c.get("/api/status").get_json()["providers"]
