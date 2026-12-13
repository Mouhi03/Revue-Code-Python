"""Orchestration: syntax -> static analysis -> explanations -> verified improved code."""
from ai import explainer
from analyzer.errors import detect_errors
from analyzer.linter import ruff_fix, run_ruff
from analyzer.metrics import analyze_metrics, compute_score
from analyzer.models import Issue
from analyzer.security import redact_secrets
from analyzer.syntax_checker import check_syntax

_ORDER = {"critique": 0, "avertissement": 1, "suggestion": 2}


def _critical_count(code):
    return sum(i.severity == "critique" for i in run_ruff(code))


def review(code: str, level: str = "Débutant", use_ai: bool = True, api_key: str = "",
           ollama_model: str = explainer.OLLAMA_DEFAULT_MODEL, ollama_host: str = explainer.OLLAMA_HOST) -> dict:
    """api_key set -> Claude; empty -> local Ollama; both unavailable -> local AST mode."""
    code = code.replace("\r\n", "\n")
    res = {"issues": [], "recommendations": [], "summary": "", "explanation": "",
           "improved_code": None, "improved_ok": False, "ai_used": False, "engine": "Analyse locale", "notes": []}
    if not code.strip():
        res["error"] = "Le code est vide."
        return res

    err = check_syntax(code)
    if err:
        res["issues"] = [Issue("critique", err[0], "SYNTAX", f"Erreur de syntaxe : {err[1]}", "ast")]
        res["summary"] = "Le code contient une erreur de syntaxe : l'analyse détaillée est impossible."
        res["recommendations"] = explainer.local_recommendations(res["issues"])
        res["recommendations"][0].update(reason="Python ne peut pas lire le fichier tant que la syntaxe est invalide.",
                                         benefit="Une fois corrigée, l'analyse complète sera disponible.")
        res["score"], res["grade"] = compute_score(res["issues"])
        return res

    seen, issues = set(), []
    for i in detect_errors(code) + analyze_metrics(code) + run_ruff(code):
        if (i.line, i.rule) not in seen:
            seen.add((i.line, i.rule))
            issues.append(i)
    issues.sort(key=lambda i: (_ORDER[i.severity], i.line))
    res["issues"] = issues
    res["score"], res["grade"] = compute_score(issues)

    data = None
    if use_ai:
        safe = redact_secrets(code)
        try:
            if api_key.strip():
                data = explainer.llm_explain(safe, issues, level, api_key.strip())
                res["engine"] = "Claude (API)"
            elif explainer.ollama_models(ollama_host) is not None:
                data = explainer.ollama_explain(safe, issues, level, ollama_model, ollama_host)
                res["engine"] = f"Ollama ({ollama_model})"
            else:
                res["notes"].append("Aucune clé API et Ollama est injoignable : analyse locale utilisée.")
            res["ai_used"] = data is not None
        except Exception as exc:  # network, JSON, quota, missing model...
            res["notes"].append(f"Moteur IA indisponible ({type(exc).__name__}) : analyse locale utilisée.")
            data = None
    if data is None:
        data = explainer.local_explain(code, level)
        data["recommendations"] = explainer.local_recommendations(issues)
        data["improved_code"] = ruff_fix(code)
        data["changes"] = "Corrections automatiques sûres appliquées par Ruff."
    res.update({k: data.get(k) or res[k] for k in ("summary", "explanation", "recommendations", "changes")
                if k in data})

    improved = data.get("improved_code")
    if improved and improved.strip() != code.strip():
        res["improved_code"] = improved
        res["improved_ok"] = check_syntax(improved) is None and _critical_count(improved) <= _critical_count(code)
    return res
