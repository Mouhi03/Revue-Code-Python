"""Request handling logic, independent of Flask so it can be unit-tested."""
from dataclasses import asdict

from ai.explainer import OLLAMA_DEFAULT_MODEL, OLLAMA_HOST, ollama_models
from analyzer.linter import ruff_available
from analyzer.security import MAX_BYTES, find_secrets, validate_upload
from pipeline import review
from report.builder import build_markdown, make_diff

LEVELS = {"Débutant", "Intermédiaire", "Expérimenté"}


def _safe_host(host: str) -> str:
    host = (host or "").strip()
    return host if host.startswith(("http://", "https://")) else OLLAMA_HOST


def status() -> dict:
    return {"ruff": ruff_available(), "ollama_host": OLLAMA_HOST, "ollama_model": OLLAMA_DEFAULT_MODEL}


def list_models(host: str) -> dict:
    found = ollama_models(_safe_host(host))
    return {"reachable": found is not None, "models": found or []}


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
               form.get("ollama_model") or OLLAMA_DEFAULT_MODEL, _safe_host(form.get("ollama_host")))
    if r.get("error"):
        return {"error": r["error"]}, 400
    r["report_md"] = build_markdown(r)
    r["diff"] = make_diff(code, r["improved_code"]) if r.get("improved_code") else ""
    r["issues"] = [asdict(i) for i in r["issues"]]
    r["secrets_masked"] = bool(use_ai and api_key.strip() and find_secrets(code))
    r["lines"] = len(code.splitlines())
    return r, 200
