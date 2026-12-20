"""One small HTTP client (standard library only, no SDK) for every AI backend:
Anthropic, any OpenAI-compatible API (OpenAI, Gemini, Grok, Groq, Mistral, DeepSeek, OpenRouter,
LM Studio, vLLM, ...) and local Ollama."""
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

OLLAMA_HOST = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2"

# kind "openai" = POST {base_url}/chat/completions with a Bearer key. Default models are only
# suggestions: the model field is free text and "Charger les modèles" lists what the key can use.
PROVIDERS = {
    "anthropic": {"label": "Anthropic (Claude)", "kind": "anthropic", "base_url": "https://api.anthropic.com",
                  "model": os.getenv("REVIEW_MODEL", "claude-sonnet-5-5"), "hint": "sk-ant-..."},
    "openai": {"label": "OpenAI (ChatGPT)", "kind": "openai", "base_url": "https://api.openai.com/v1",
               "model": "gpt-4o-mini", "hint": "sk-..."},
    "gemini": {"label": "Google Gemini", "kind": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "model": "gemini-2.5-flash", "hint": "AIza..."},
    "xai": {"label": "xAI (Grok)", "kind": "openai", "base_url": "https://api.x.ai/v1",
            "model": "grok-4", "hint": "xai-..."},
    "groq": {"label": "Groq", "kind": "openai", "base_url": "https://api.groq.com/openai/v1",
             "model": "llama-3.3-70b-versatile", "hint": "gsk_..."},
    "mistral": {"label": "Mistral", "kind": "openai", "base_url": "https://api.mistral.ai/v1",
                "model": "mistral-large-latest", "hint": ""},
    "deepseek": {"label": "DeepSeek", "kind": "openai", "base_url": "https://api.deepseek.com/v1",
                 "model": "deepseek-chat", "hint": "sk-..."},
    "openrouter": {"label": "OpenRouter (tous les modèles)", "kind": "openai",
                   "base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini", "hint": "sk-or-..."},
    "custom": {"label": "Personnalisé (compatible OpenAI)", "kind": "openai", "base_url": "", "model": "",
               "hint": ""},
}
_PREFIXES = (("sk-ant-", "anthropic"), ("sk-or-", "openrouter"), ("xai-", "xai"), ("gsk_", "groq"),
             ("AIza", "gemini"), ("sk-", "openai"))
_TEMPERATURE = {"groq", "mistral", "deepseek", "custom", "openrouter", "gemini"}
_NOT_CHAT = ("embed", "whisper", "tts", "dall-e", "moderation", "image", "audio", "realtime", "transcribe",
             "imagen", "veo", "aqa", "rerank", "guard")


class AIError(Exception):
    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status


@dataclass
class Engine:
    provider: str
    kind: str          # anthropic | openai | ollama
    model: str
    base_url: str
    api_key: str = ""
    label: str = ""

    @property
    def cloud(self) -> bool:
        return self.kind != "ollama"


def detect_provider(api_key: str):
    key = (api_key or "").strip()
    return next((p for prefix, p in _PREFIXES if key.startswith(prefix)), None)


def clean_url(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    return url if url.startswith(("http://", "https://")) else ""


def resolve(provider="auto", api_key="", model="", base_url="", ollama_host=OLLAMA_HOST,
            ollama_model=OLLAMA_DEFAULT_MODEL):
    """Pick the engine. Empty key -> local Ollama (unless a custom URL is given). Returns None when
    Ollama is wanted but unreachable. Raises AIError when the choice is impossible."""
    provider, key = (provider or "auto").strip().lower(), (api_key or "").strip()
    if provider == "custom":
        base = clean_url(base_url)
        if not base:
            raise AIError("URL de base manquante pour le fournisseur personnalisé (ex. http://localhost:1234/v1).")
        if not model.strip():
            raise AIError("Indiquez le nom du modèle pour le fournisseur personnalisé.")
        return Engine("custom", "openai", model.strip(), base, key, f"Personnalisé ({model.strip()})")
    if provider == "ollama" or not key:
        if ollama_models(ollama_host) is None:
            return None
        return Engine("ollama", "ollama", ollama_model or OLLAMA_DEFAULT_MODEL, ollama_host, "",
                      f"Ollama ({ollama_model or OLLAMA_DEFAULT_MODEL})")
    if provider in ("auto", ""):
        provider = detect_provider(key)
        if not provider:
            raise AIError("Fournisseur non reconnu pour cette clé : choisissez-le dans la liste.")
    if provider not in PROVIDERS:
        raise AIError(f"Fournisseur inconnu : {provider}.")
    info = PROVIDERS[provider]
    mdl = (model or "").strip() or info["model"]
    return Engine(provider, info["kind"], mdl, info["base_url"], key, f"{info['label']} - {mdl}")


# ---------------------------------------------------------------- HTTP
def _message(body: str) -> str:
    try:
        d = json.loads(body)
        err = d.get("error", d) if isinstance(d, dict) else d
        if isinstance(err, list) and err:
            err = err[0].get("error", err[0]) if isinstance(err[0], dict) else err[0]
        if isinstance(err, dict):
            return str(err.get("message") or err.get("error") or "")[:300]
        return str(err)[:300]
    except (ValueError, AttributeError):
        return body[:300]


def _friendly(status: int, body: str) -> str:
    detail = _message(body)
    base = {401: "Clé API refusée (401) : vérifiez qu'elle est correcte et active.",
            403: "Accès refusé (403) : la clé n'a pas le droit d'utiliser ce modèle ou cette région.",
            404: "Modèle ou URL introuvable (404) : vérifiez le nom du modèle.",
            429: "Quota ou limite de débit atteint (429) : réessayez plus tard ou changez de modèle.",
            402: "Crédit insuffisant (402) sur ce compte."}.get(status, f"Erreur du service IA ({status}).")
    return f"{base} {detail}".strip()


def _request(url, payload=None, headers=None, timeout=300):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json", "User-Agent": "PyMentor/2.0",
                                             **(headers or {})}, method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise AIError(_friendly(e.code, e.read().decode("utf-8", "replace")), e.code) from None
    except urllib.error.URLError as e:
        raise AIError(f"Connexion impossible : {e.reason}") from None
    except (TimeoutError, OSError):
        raise AIError("Délai dépassé : le service IA n'a pas répondu à temps.") from None
    except ValueError:
        raise AIError("Réponse illisible du service IA (pas du JSON).") from None


def _auth(eng_or_provider, key):
    if eng_or_provider == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    return {"Authorization": f"Bearer {key}"} if key else {}


def _chat_once(eng: Engine, system: str, user: str, max_tokens: int, minimal: bool) -> str:
    if eng.kind == "anthropic":
        d = _request(eng.base_url + "/v1/messages",
                     {"model": eng.model, "max_tokens": max_tokens, "system": system,
                      "messages": [{"role": "user", "content": user}]}, _auth("anthropic", eng.api_key))
        return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    if eng.kind == "ollama":
        payload = {"model": eng.model, "stream": False, "format": "json",
                   "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 4096},
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        d = _request(eng.base_url.rstrip("/") + "/api/chat", payload, timeout=600)
        return d["message"]["content"]
    payload = {"model": eng.model, "messages": [{"role": "system", "content": system},
                                                {"role": "user", "content": user}]}
    payload["max_completion_tokens" if eng.provider == "openai" else "max_tokens"] = max_tokens
    if not minimal:
        payload["response_format"] = {"type": "json_object"}
        if eng.provider in _TEMPERATURE:
            payload["temperature"] = 0.2
    d = _request(eng.base_url + "/chat/completions", payload, _auth("openai", eng.api_key))
    try:
        return d["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, TypeError):
        raise AIError("Réponse inattendue du service IA.") from None


def chat(eng: Engine, system: str, user: str, max_tokens: int = 8000) -> str:
    """Send one prompt, return the raw text. Retries once with minimal options when the model
    rejects response_format / temperature / a large max_tokens (HTTP 400/422)."""
    try:
        try:
            return _chat_once(eng, system, user, max_tokens, False)
        except AIError as e:
            if e.status in (400, 422) and eng.kind == "openai":
                return _chat_once(eng, system, user, min(max_tokens, 4096), True)
            raise
    except AIError as e:
        if eng.api_key:
            raise AIError(str(e).replace(eng.api_key, "***"), e.status) from None
        raise


# ---------------------------------------------------------------- model listing
def ollama_models(host=OLLAMA_HOST):
    """Installed Ollama models, or None if the server is unreachable."""
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=2) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except Exception:
        return None


def list_models(provider: str, api_key: str, base_url: str = "") -> list:
    """Model ids the key can use (chat models only)."""
    key = (api_key or "").strip()
    provider = (provider or "auto").lower()
    if provider in ("auto", ""):
        provider = detect_provider(key) or ""
    if provider == "custom":
        base, kind = clean_url(base_url), "openai"
    elif provider in PROVIDERS:
        base, kind = PROVIDERS[provider]["base_url"], PROVIDERS[provider]["kind"]
    else:
        raise AIError("Choisissez un fournisseur (ou collez une clé reconnaissable).")
    if not base:
        raise AIError("URL de base manquante.")
    if not key and provider != "custom":
        raise AIError("Collez d'abord votre clé API.")
    if kind == "anthropic":
        d = _request(base + "/v1/models?limit=100", None, _auth("anthropic", key), timeout=20)
    else:
        d = _request(base + "/models", None, _auth("openai", key), timeout=20)
    ids = []
    for m in d.get("data", d.get("models", [])):
        mid = (m.get("id") or m.get("name") or "") if isinstance(m, dict) else str(m)
        mid = mid.removeprefix("models/")
        if mid and not any(w in mid.lower() for w in _NOT_CHAT):
            ids.append(mid)
    return sorted(set(ids))
