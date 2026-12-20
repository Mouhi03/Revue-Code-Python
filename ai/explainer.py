<<<<<<< HEAD
"""Explanations, recommendations and extra bug hunting. Works with any provider (see providers.py),
with a local AST-based fallback so the app always works offline."""
import ast
import json
import re
from concurrent.futures import ThreadPoolExecutor

from . import providers
from .prompts import FIND_PROMPT, SYSTEM_PROMPT, build_find_prompt, build_user_prompt
from .providers import OLLAMA_DEFAULT_MODEL, OLLAMA_HOST, ollama_models  # noqa: F401  (re-exported)

CHUNK_LINES, CHUNK_OVERLAP, MAX_AI_ISSUES = 150, 15, 60
SEVERITIES = ("critique", "avertissement", "suggestion")
=======
"""Explanations and recommendations. Uses Claude if ANTHROPIC_API_KEY is set,
otherwise a local AST-based fallback so the app always works offline."""
import ast
import json
import os

from .prompts import SYSTEM_PROMPT, build_user_prompt

DEFAULT_MODEL = os.getenv("REVIEW_MODEL", "claude-sonnet-5-5")
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8

RULE_HELP = {
    "AST-LONG": ("Une longue fonction fait trop de choses à la fois.", "Découpez-la en petites fonctions : plus lisible et testable."),
    "AST-NEST": ("Trop de niveaux d'imbrication rendent le flux difficile à suivre.", "Utilisez des retours anticipés ou extrayez des fonctions."),
    "AST-CPLX": ("Beaucoup de branches = beaucoup de cas à tester.", "Simplifiez la logique pour réduire les risques de bugs."),
    "AST-NAME": ("Un nom court ne dit pas ce que contient la variable.", "Des noms explicites rendent le code auto-documenté."),
    "AST-UNUSED": ("Une variable inutilisée est souvent un reste ou une erreur.", "Supprimez-la ou utilisez-la : code plus clair."),
    "AST-DUP": ("Le même bloc est copié à plusieurs endroits.", "Factorisez dans une fonction : une seule correction à faire."),
    "AST-DOC": ("Sans docstring, il faut lire tout le code pour comprendre la fonction.", "Une phrase suffit pour documenter le rôle."),
    "AST-MUTDEF": ("La valeur par défaut mutable est partagée entre tous les appels.", "Utilisez None puis créez la liste dans la fonction."),
    "AST-BARE": ("'except:' attrape aussi KeyboardInterrupt et masque les vrais bugs.", "Précisez le type d'exception attendu."),
    "AST-EVAL": ("eval/exec exécutent du texte comme du code : faille de sécurité.", "Utilisez ast.literal_eval ou une logique explicite."),
    "F821": ("Python ne connaît pas ce nom : le programme s'arrêtera avec une NameError.", "Corrigez la faute de frappe ou définissez/importez le nom."),
    "F823": ("La variable est lue ou modifiée avant d'avoir une valeur locale.", "Initialisez-la avant, passez-la en paramètre ou déclarez 'global'."),
    "F811": ("La seconde définition remplace silencieusement la première.", "Renommez ou supprimez l'une des deux."),
    "F632": ("'is' compare l'identité des objets, pas leur valeur.", "Utilisez '==' pour comparer des valeurs."),
    "E711": ("== None peut être trompeur avec certains objets.", "Utilisez 'is None'."),
    "E712": ("Comparer à True/False est redondant.", "Utilisez directement la condition."),
    "F706": ("'return' n'a de sens que dans une fonction.", "Placez-le dans une fonction."),
    "F701": ("'break'/'continue' n'ont de sens que dans une boucle.", "Placez-le dans une boucle."),
    "F541": ("Un f-string sans expression est inutile.", "Retirez le 'f'."),
    "AST-ZERODIV": ("Diviser par zéro lève ZeroDivisionError.", "Utilisez un diviseur valide ou testez-le avant."),
    "AST-TYPEERR": ("On ne peut pas additionner str et nombre.", "Convertissez avec str() ou utilisez un f-string."),
    "AST-INPUT": ("input() renvoie toujours du texte.", "Convertissez avec int()/float() avant de calculer ou comparer."),
    "AST-ARITY": ("Le nombre d'arguments ne correspond pas à la définition de la fonction.", "Alignez l'appel sur la signature."),
    "AST-UNREACH": ("Ce code ne sera jamais exécuté.", "Supprimez-le ou corrigez la logique."),
    "AST-INFLOOP": ("Sans condition de sortie, le programme ne s'arrête jamais.", "Ajoutez un break ou une condition d'arrêt."),
    "AST-SHADOW": ("Le nom remplace une fonction native : elle devient inutilisable dans cette portée.", "Choisissez un autre nom (ex. valeurs au lieu de list)."),
    "AST-SWALLOW": ("Ignorer une exception cache les bugs.", "Journalisez l'erreur ou traitez-la explicitement."),
    "AST-RANGELEN": ("range(len(x)) est verbeux et source d'erreurs d'indices.", "Utilisez 'for item in x' ou enumerate()."),
<<<<<<< HEAD
    "SYNTAX": ("Python ne peut pas lire cette ligne : le programme ne démarre pas tant qu'elle est invalide.",
               "Corrigez la syntaxe : le reste du fichier pourra alors s'exécuter."),
    "AST-ATTR": ("Ce type de donnée n'a pas cette méthode ou cet attribut : le programme s'arrêtera avec une AttributeError.",
                 "Utilisez une méthode qui existe pour ce type (ex. append pour une liste)."),
    "AST-INDEX": ("L'index demandé dépasse la taille de la séquence : IndexError à l'exécution.",
                  "Utilisez un index valide ou vérifiez len() avant d'accéder à l'élément."),
    "AST-KEY": ("Cette clé n'existe pas dans le dictionnaire : KeyError à l'exécution.",
                "Utilisez dict.get(clé) ou ajoutez d'abord la clé."),
    "AST-VALUE": ("Cette chaîne ne représente pas un nombre : la conversion échoue avec une ValueError.",
                  "Convertissez une valeur valide, ou entourez la conversion d'un try/except ValueError."),
    "AST-SELF": ("Une méthode reçoit toujours l'objet comme premier argument : sans 'self', l'appel plante.",
                 "Ajoutez 'self' (ou @staticmethod si l'objet n'est pas utilisé)."),
    "AST-NORETURN": ("Cette fonction n'a pas de 'return' avec valeur : la variable recevra None.",
                     "Ajoutez un 'return' avec la valeur voulue, ou n'utilisez pas le résultat."),
    "AST-RECUR": ("Sans condition d'arrêt, la fonction s'appelle indéfiniment : RecursionError.",
                  "Ajoutez un cas de base (un 'if' qui retourne sans rappeler la fonction)."),
    "AST-IGNORED": ("Cet appel produit un résultat qui est aussitôt jeté : la ligne n'a aucun effet.",
                    "Stockez le résultat dans une variable ou supprimez la ligne."),
    "IA": ("Problème repéré par la relecture IA du code.", "Corriger ce point évite un comportement incorrect."),
=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    "F401": ("Un import inutilisé alourdit le fichier.", "Supprimez-le."),
    "F841": ("Variable locale assignée mais jamais lue.", "Supprimez-la ou utilisez-la."),
}


def local_explain(code: str, level: str) -> dict:
    tree = ast.parse(code)
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    loops = sum(isinstance(n, (ast.For, ast.While)) for n in ast.walk(tree))
    conds = sum(isinstance(n, ast.If) for n in ast.walk(tree))
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                     {n.module or "." for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    summary = (f"Programme de {len(code.splitlines())} lignes : {len(funcs)} fonction(s), "
               f"{len(classes)} classe(s), {loops} boucle(s), {conds} condition(s).")
    parts = []
    if imports:
        parts.append(f"**Modules importés :** {', '.join(imports)}.")
    for fn in funcs:
        args = ", ".join(a.arg for a in fn.args.args)
        doc = (ast.get_docstring(fn) or "").split("\n")[0]
        ret = "retourne une valeur" if any(isinstance(n, ast.Return) and n.value for n in ast.walk(fn)) \
            else "ne retourne pas de valeur"
        parts.append(f"- `{fn.name}({args})` : {doc or 'rôle non documenté'} — {ret}.")
    if level == "Débutant":
        parts.append("\n*Rappel : une fonction est un bloc de code réutilisable ; une boucle répète des "
                     "instructions ; une condition (`if`) choisit entre plusieurs chemins.*")
    if level == "Expérimenté":
        from analyzer.metrics import _complexity
        parts.append("\n**Complexité cyclomatique :** " +
                     ", ".join(f"{f.name}={_complexity(f)}" for f in funcs) if funcs else "")
    parts.append("\n*(Explication générée localement, sans IA. Ajoutez une clé API pour une explication plus riche.)*")
    return {"summary": summary, "explanation": "\n".join(parts)}


def local_recommendations(issues) -> list:
    recs = []
    for i in issues:
        reason, benefit = RULE_HELP.get(i.rule, ("Signalé par l'analyse statique.", "Code plus propre et plus sûr."))
        recs.append({"line": i.line, "severity": i.severity, "problem": i.message,
                     "reason": reason, "benefit": benefit,
                     "caution": "Vérifiez que le comportement du programme reste identique."})
    return recs


<<<<<<< HEAD
def _parse(text: str) -> dict:
    """Parse the model's JSON, tolerating markdown fences and text around the object."""
    text = (text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Réponse IA sans JSON exploitable")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        raise ValueError("Réponse IA tronquée ou mal formée (JSON invalide)") from None


def ai_explain(eng, code, issues, level) -> dict:
    data = _parse(providers.chat(eng, SYSTEM_PROMPT, build_user_prompt(code, issues, level)))
    if not isinstance(data.get("recommendations"), list):
        data["recommendations"] = []
    return data


def _chunks(code: str):
    lines = code.split("\n")
    if len(lines) <= CHUNK_LINES + CHUNK_OVERLAP:
        return [(1, code)]
    out, start = [], 0
    while start < len(lines):
        end = min(start + CHUNK_LINES, len(lines))
        out.append((start + 1, "\n".join(lines[start:end])))
        if end == len(lines):
            break
        start = end - CHUNK_OVERLAP
    return out


def _words(text):
    return set(re.findall(r"\w{4,}", text.lower()))


def ai_find_issues(eng, code, known):
    """Ask the model for problems the static analysis did not catch. Long files are reviewed in
    overlapping chunks so nothing is skimmed. Returns (list of {line,severity,message}, error or None)."""
    def one(chunk):
        start, text = chunk
        rng = range(start, start + text.count("\n") + 1)
        try:
            raw = providers.chat(eng, FIND_PROMPT, build_find_prompt(text, start, [i for i in known if i.line in rng]),
                                 max_tokens=4000)
            return _parse(raw).get("issues", []), None
        except (providers.AIError, ValueError) as exc:
            return [], exc

    chunks = _chunks(code)
    with ThreadPoolExecutor(max_workers=1 if eng.kind == "ollama" else 4) as pool:
        results = list(pool.map(one, chunks))
    nlines = len(code.split("\n"))
    found, errors = [], [e for _r, e in results if e]
    for items, _e in results:
        for it in items if isinstance(items, list) else []:
            try:
                line, msg = int(it["line"]), str(it["message"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            sev = it.get("severity") if it.get("severity") in SEVERITIES else "avertissement"
            if not msg or not 1 <= line <= nlines:
                continue
            clash = any(k.line == line and (_words(msg) & _words(k.message)) and
                        len(_words(msg) & _words(k.message)) / max(1, len(_words(msg) | _words(k.message))) > .25
                        for k in known)
            dup = any(f["line"] == line and _words(f["message"]) == _words(msg) for f in found)
            if not clash and not dup:
                found.append({"line": line, "severity": sev, "message": msg})
    if errors and len(errors) == len(chunks):
        return [], errors[0]
    return found[:MAX_AI_ISSUES], None
=======
import urllib.request

OLLAMA_HOST = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2"


def _parse(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    for key in ("summary", "explanation", "recommendations"):
        if key not in data:
            raise ValueError(f"Réponse IA incomplète : '{key}' manquant")
    return data


def llm_explain(code, issues, level, api_key, model=DEFAULT_MODEL) -> dict:
    import anthropic  # optional dependency, imported lazily
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(model=model, max_tokens=4000, system=SYSTEM_PROMPT,
                                 messages=[{"role": "user", "content": build_user_prompt(code, issues, level)}])
    return _parse("".join(b.text for b in msg.content if b.type == "text"))


def ollama_models(host=OLLAMA_HOST):
    """Installed Ollama models, or None if the server is unreachable."""
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=2) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except Exception:
        return None


def ollama_explain(code, issues, level, model=OLLAMA_DEFAULT_MODEL, host=OLLAMA_HOST) -> dict:
    payload = {"model": model, "stream": False, "format": "json", "options": {"temperature": 0.2},
               "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": build_user_prompt(code, issues, level)}]}
    req = urllib.request.Request(host.rstrip("/") + "/api/chat", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return _parse(json.load(r)["message"]["content"])
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
