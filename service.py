"""Request handling logic, independent of Flask so it can be unit-tested."""
from dataclasses import asdict

<<<<<<< HEAD
from ai import providers
from ai.providers import OLLAMA_DEFAULT_MODEL, OLLAMA_HOST, ollama_models
=======
from ai.explainer import OLLAMA_DEFAULT_MODEL, OLLAMA_HOST, ollama_models
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
from analyzer.linter import ruff_available
from analyzer.security import MAX_BYTES, find_secrets, validate_upload
from pipeline import review
from report.builder import build_markdown, make_diff

LEVELS = {"Débutant", "Intermédiaire", "Expérimenté"}


def _safe_host(host: str) -> str:
    host = (host or "").strip()
    return host if host.startswith(("http://", "https://")) else OLLAMA_HOST


def status() -> dict:
<<<<<<< HEAD
    return {"ruff": ruff_available(), "ollama_host": OLLAMA_HOST, "ollama_model": OLLAMA_DEFAULT_MODEL,
            "providers": {k: {"label": v["label"], "model": v["model"], "hint": v["hint"]}
                          for k, v in providers.PROVIDERS.items()}}
=======
    return {"ruff": ruff_available(), "ollama_host": OLLAMA_HOST, "ollama_model": OLLAMA_DEFAULT_MODEL}
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8


def list_models(host: str) -> dict:
    found = ollama_models(_safe_host(host))
    return {"reachable": found is not None, "models": found or []}


<<<<<<< HEAD
def list_provider_models(form) -> dict:
    """Models available for an API key. The key is used for this one request and never stored."""
    try:
        models = providers.list_models(form.get("provider", "auto"), form.get("api_key", ""), form.get("base_url", ""))
    except providers.AIError as exc:
        return {"models": [], "error": str(exc)}
    return {"models": models, "error": None if models else "Aucun modèle de discussion trouvé pour cette clé."}


=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
def run_review(form, file=None):
    """form: mapping of text fields. file: (filename, bytes) or None. Returns (payload, http_status)."""
    if file:
        code, err = validate_upload(*file)
        if err:
            return {"error": err}, 400
    else:
        code = form.get("code", "")
        if len(code.encode("utf-8")) > MAX_BYTES:
            return {"error": f"Code trop volumineux (max {MAX_BYTES // 1024} Ko)."}, 400
    if not code.strip():
        return {"error": "Le code est vide : saisissez ou importez du code Python."}, 400

    level = form.get("level") if form.get("level") in LEVELS else "Débutant"
    use_ai = form.get("use_ai", "true") == "true"
    api_key = form.get("api_key", "")
    r = review(code, level, use_ai, api_key,
<<<<<<< HEAD
               form.get("ollama_model") or OLLAMA_DEFAULT_MODEL, _safe_host(form.get("ollama_host")),
               provider=form.get("provider", "auto"), model=form.get("model", ""),
               base_url=form.get("base_url", ""))
=======
               form.get("ollama_model") or OLLAMA_DEFAULT_MODEL, _safe_host(form.get("ollama_host")))
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    if r.get("error"):
        return {"error": r["error"]}, 400
    r["report_md"] = build_markdown(r)
    r["diff"] = make_diff(code, r["improved_code"]) if r.get("improved_code") else ""
    r["issues"] = [asdict(i) for i in r["issues"]]
<<<<<<< HEAD
    r["secrets_masked"] = bool(use_ai and r.get("cloud") and find_secrets(code))
=======
    r["secrets_masked"] = bool(use_ai and api_key.strip() and find_secrets(code))
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    r["lines"] = len(code.splitlines())
    return r, 200
