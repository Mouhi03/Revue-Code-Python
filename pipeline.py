<<<<<<< HEAD
"""Orchestration: syntax (all errors) -> static analysis -> AI bug hunt -> explanations -> verified improved code."""
import ast
import re
from collections import Counter

from ai import explainer, providers
=======
"""Orchestration: syntax -> static analysis -> explanations -> verified improved code."""
from ai import explainer
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
from analyzer.errors import detect_errors
from analyzer.linter import ruff_fix, run_ruff
from analyzer.metrics import analyze_metrics, compute_score
from analyzer.models import Issue
from analyzer.security import redact_secrets
<<<<<<< HEAD
from analyzer.syntax_checker import check_compile, check_syntax, collect_syntax_errors

_ORDER = {"critique": 0, "avertissement": 1, "suggestion": 2}
# rules whose message names a variable/import: unreliable when that name appears on a neutralised line
_NAME_RULES = {"F821", "F823", "F401", "F841"}
=======
from analyzer.syntax_checker import check_syntax

_ORDER = {"critique": 0, "avertissement": 1, "suggestion": 2}
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8


def _critical_count(code):
    return sum(i.severity == "critique" for i in run_ruff(code))


<<<<<<< HEAD
def _static_issues(recovered, neutral, original_lines):
    """Static analysis of the (possibly repaired) code, without artefacts of the repair."""
    try:
        raw = detect_errors(recovered) + analyze_metrics(recovered) + run_ruff(recovered)
    except SyntaxError:
        return []
    broken_names = set()
    for n in neutral:
        broken_names |= set(re.findall(r"[A-Za-z_]\w*", original_lines[n - 1]))
    out = []
    for i in raw:
        if i.line in neutral:
            continue
        if i.rule in _NAME_RULES and broken_names & set(re.findall(r"['`]([A-Za-z_]\w*)['`]", i.message)):
            continue
        out.append(i)
    return out


_EQUIV = {"E722": "AST-BARE", "S110": "AST-SWALLOW", "SIM105": "AST-SWALLOW", "S307": "AST-EVAL"}


def _dedupe(issues):
    """One issue per (line, rule); Ruff duplicates of our own equivalent rule are dropped."""
    keys = {(i.line, i.rule) for i in issues}
    seen, out = set(), []
    for i in issues:
        if (i.line, i.rule) in seen or (i.line, _EQUIV.get(i.rule)) in keys:
            continue
        seen.add((i.line, i.rule))
        out.append(i)
    return out


def _normalise_recs(recs):
    out = []
    for r in recs if isinstance(recs, list) else []:
        if not isinstance(r, dict) or not r.get("problem"):
            continue
        try:
            line = int(r.get("line"))
        except (TypeError, ValueError):
            line = None
        sev = r.get("severity") if r.get("severity") in _ORDER else "avertissement"
        out.append({"line": line, "severity": sev, "problem": str(r["problem"]), "reason": str(r.get("reason", "")),
                    "benefit": str(r.get("benefit", "")), "caution": str(r.get("caution", ""))})
    return out


def _complete_recommendations(ai_recs, issues):
    """Every detected issue gets a recommendation: AI ones first, local ones fill the gaps."""
    covered = Counter(r["line"] for r in ai_recs)
    recs = list(ai_recs)
    for rec, issue in zip(explainer.local_recommendations(issues), issues):
        if covered[issue.line] > 0:
            covered[issue.line] -= 1
        else:
            recs.append(rec)
    recs.sort(key=lambda r: (_ORDER.get(r["severity"], 2), r["line"] if r["line"] is not None else 10 ** 9))
    return recs


def review(code: str, level: str = "Débutant", use_ai: bool = True, api_key: str = "",
           ollama_model: str = providers.OLLAMA_DEFAULT_MODEL, ollama_host: str = providers.OLLAMA_HOST,
           provider: str = "auto", model: str = "", base_url: str = "") -> dict:
    """Key given -> that provider (auto-detected from the key); empty key -> local Ollama;
    nothing available -> local AST + Ruff mode."""
    code = code.replace("\r\n", "\n")
    res = {"issues": [], "recommendations": [], "summary": "", "explanation": "", "improved_code": None,
           "improved_ok": False, "ai_used": False, "cloud": False, "engine": "Analyse locale", "notes": []}
=======
def review(code: str, level: str = "Débutant", use_ai: bool = True, api_key: str = "",
           ollama_model: str = explainer.OLLAMA_DEFAULT_MODEL, ollama_host: str = explainer.OLLAMA_HOST) -> dict:
    """api_key set -> Claude; empty -> local Ollama; both unavailable -> local AST mode."""
    code = code.replace("\r\n", "\n")
    res = {"issues": [], "recommendations": [], "summary": "", "explanation": "",
           "improved_code": None, "improved_ok": False, "ai_used": False, "engine": "Analyse locale", "notes": []}
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    if not code.strip():
        res["error"] = "Le code est vide."
        return res

<<<<<<< HEAD
    # 1. every syntax error, then analyse the rest of the file anyway
    syn, recovered, neutral = collect_syntax_errors(code)
    if not syn:
        comp = check_compile(code)
        syn = [comp] if comp else []
    issues = [Issue("critique", ln, "SYNTAX", msg, "ast") for ln, msg in syn]
    if syn and check_syntax(recovered) is not None:
        res["notes"].append("Le fichier est trop endommagé pour une analyse complète : seules les erreurs de syntaxe sont listées.")
        recovered = None
    elif neutral:
        res["notes"].append(f"{len(syn)} erreur(s) de syntaxe : les lignes concernées sont ignorées pour analyser le reste du fichier.")
    if recovered is not None:
        issues += _static_issues(recovered, neutral, code.split("\n"))
    issues = _dedupe(issues)

    # 2. AI: hunt for more bugs, then explain everything
    data = None
    if use_ai:
        safe = redact_secrets(code)
        try:
            eng = providers.resolve(provider, api_key, model, base_url, ollama_host, ollama_model)
            if eng is None:
                res["notes"].append("Aucune clé API et Ollama est injoignable : analyse locale utilisée.")
            else:
                res["engine"], res["cloud"] = eng.label, eng.cloud
                extra, err = explainer.ai_find_issues(eng, safe, issues)
                if err:
                    res["notes"].append(f"Recherche d'erreurs supplémentaires par l'IA impossible : {err}")
                if extra:
                    issues += [Issue(e["severity"], e["line"], "IA", e["message"], "ia") for e in extra]
                    res["notes"].append(f"L'IA a repéré {len(extra)} problème(s) de plus que l'analyse statique.")
                data = explainer.ai_explain(eng, safe, sorted(issues, key=lambda i: (_ORDER[i.severity], i.line)), level)
                res["ai_used"] = True
        except (providers.AIError, ValueError) as exc:
            res["notes"].append(f"Moteur IA indisponible : {exc} Analyse locale utilisée.")
            res["engine"], res["cloud"] = "Analyse locale", False
        except Exception as exc:  # unexpected: never lose the static results
            res["notes"].append(f"Moteur IA indisponible ({type(exc).__name__}) : analyse locale utilisée.")
            res["engine"], res["cloud"] = "Analyse locale", False

=======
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
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    issues.sort(key=lambda i: (_ORDER[i.severity], i.line))
    res["issues"] = issues
    res["score"], res["grade"] = compute_score(issues)

<<<<<<< HEAD
    if data is None:
        try:
            data = explainer.local_explain(code, level)
        except SyntaxError:
            data = {"summary": "Le code contient des erreurs de syntaxe : le fonctionnement ne peut pas être décrit "
                               "tant qu'elles ne sont pas corrigées.", "explanation": ""}
        data["improved_code"] = None if syn else ruff_fix(code)
        data["changes"] = "Corrections automatiques sûres appliquées par Ruff."
    res["recommendations"] = _complete_recommendations(_normalise_recs(data.get("recommendations")), issues)
    for k in ("summary", "explanation", "changes"):
        res[k] = data.get(k) or res.get(k, "")

    improved = data.get("improved_code")
    if isinstance(improved, str) and improved.strip() and improved.strip() != code.strip():
=======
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
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
        res["improved_code"] = improved
        res["improved_ok"] = check_syntax(improved) is None and _critical_count(improved) <= _critical_count(code)
    return res
