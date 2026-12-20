<<<<<<< HEAD
"""Syntax checking with error recovery: reports EVERY syntax error, not only the first one.

ast.parse stops at the first SyntaxError. To keep analysing the rest of the file we neutralise the
offending statement (never inserting or deleting lines, so line numbers stay exact), parse again,
and repeat. The code is only parsed / compiled, never executed."""
import ast
import re

_FR = [
    (r"^invalid syntax\. Perhaps you forgot a comma", "Syntaxe invalide : virgule oubliée entre deux éléments ?"),
    (r"^invalid syntax$", "Syntaxe invalide (symbole inattendu ou mal placé)."),
    (r"^expected ':'", "Il manque ':' à la fin de la ligne."),
    (r"^'(.)' was never closed", "Le symbole '{0}' n'est jamais fermé."),
    (r"^unmatched '(.)'", "Le symbole '{0}' n'a pas d'ouvrant correspondant."),
    (r"closing parenthesis '(.)' does not match opening parenthesis '(.)'", "Parenthèses incohérentes : '{0}' ne ferme pas '{1}'."),
    (r"^unterminated string literal", "Chaîne de caractères non terminée (guillemet manquant)."),
    (r"^unterminated triple-quoted", "Chaîne entre triples guillemets jamais fermée."),
    (r"^unexpected indent", "Indentation inattendue."),
    (r"^unindent does not match", "Indentation incohérente avec les blocs précédents."),
    (r"^expected an indented block", "Un bloc indenté est attendu après cette ligne."),
    (r"^Missing parentheses in call to 'print'", "print est une fonction : écrivez print(...)."),
    (r"^invalid decimal literal", "Nombre ou nom invalide (un identifiant ne peut pas commencer par un chiffre)."),
    (r"^cannot assign to (.+?) here", "Affectation impossible vers {0} (vouliez-vous écrire '==' ?)."),
    (r"^expected '(.+?)'", "Symbole attendu : '{0}'."),
    (r"^invalid character", "Caractère invalide dans le code (guillemet typographique ?)."),
    (r"^positional argument follows keyword argument", "Un argument positionnel ne peut pas suivre un argument nommé."),
    (r"^non-default argument follows default argument", "Un paramètre sans valeur par défaut ne peut pas suivre un paramètre avec valeur par défaut."),
]
_OPENERS = [(r"def\b", "def _broken_():"), (r"async\s+def\b", "async def _broken_():"),
            (r"class\b", "class _Broken:"), (r"if\b", "if 1:"), (r"elif\b", "elif 1:"), (r"else\b", "else:"),
            (r"for\b", "for _ in ():"), (r"while\b", "while 1:"), (r"try\b", "try:"),
            (r"except\b", "except Exception:"), (r"finally\b", "finally:"), (r"with\b", "with 1:")]
_STMT_START = re.compile(r"^(def|class|if|for|while|try|with|import|from|return|async|@)\b|^@|^\w+\s*=")


def _translate(msg: str) -> str:
    for pat, fr in _FR:
        m = re.search(pat, msg)
        if m:
            return fr.format(*m.groups())
    return f"Erreur de syntaxe : {msg}"


def check_syntax(code: str):
    """None if valid, else (line, message) for the FIRST error. Parsing only, no execution."""
=======
import ast


def check_syntax(code: str):
    """None if valid, else (line, message). Parsing only, no execution."""
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    try:
        ast.parse(code)
        return None
    except SyntaxError as err:
        return (err.lineno or 1, err.msg)
    except (ValueError, RecursionError) as err:
        return (1, str(err))
<<<<<<< HEAD


def check_compile(code: str):
    """Errors only found at compile time (duplicate argument, nonlocal at module level...).
    compile() builds bytecode but never runs it."""
    try:
        compile(code, "<code>", "exec", dont_inherit=True)
    except SyntaxError as err:
        if "outside" in err.msg:  # return/break/continue outside: already covered by F706/F701
            return None
        return (err.lineno or 1, _translate(err.msg))
    except (ValueError, RecursionError, MemoryError):
        return None
    return None


def _strip_comment(line: str) -> str:
    out, quote, i = [], None, 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\":
                out.append(line[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == "#":
            break
        out.append(c)
        i += 1
    return "".join(out).rstrip()


def _indent(line: str) -> str:
    return line[:len(line) - len(line.lstrip())]


def _prev_indent(lines, idx):
    for j in range(idx - 1, -1, -1):
        if lines[j].strip():
            return _indent(lines[j])
    return ""


def _replacement(line: str) -> str:
    """Smallest valid stand-in for a broken line, keeping its indentation and block role."""
    ind, body = _indent(line), line.strip()
    for pat, rep in _OPENERS:  # a block header (often just missing its ':') keeps its role
        if re.match(pat, body):
            return ind + rep
    return ind + "pass"


_STMT_KW = re.compile(r"(def|class|import|from|if|elif|else|for|while|try|except|finally|with|return|async)\b|@|"
                      r"[A-Za-z_][\w.]*\s*(=(?!=)|\()")


def _unclosed_brackets(lines):
    """[(opener_line, char, stmt_line)]: brackets still open when a new top-level statement starts,
    which valid Python never does. Strings and comments are skipped."""
    stack, found, triple = [], [], None
    for n, line in enumerate(lines, 1):
        if stack and triple is None and line and not line[0].isspace() and _STMT_KW.match(line):
            found.append((stack[0][0], stack[0][1], n))
            stack = []
        i = 0
        while i < len(line):
            if triple:
                j = line.find(triple, i)
                if j < 0:
                    break
                i, triple = j + 3, None
                continue
            c = line[i]
            if c == "#":
                break
            if line.startswith(('"""', "\'\'\'"), i):
                triple = line[i:i + 3]
                i += 3
                continue
            if c in "\"'":
                i += 1
                while i < len(line) and line[i] != c:
                    i += 2 if line[i] == "\\" else 1
                i += 1
                continue
            if c in "([{":
                stack.append((n, c))
            elif c in ")]}" and stack:
                stack.pop()
            i += 1
    return found


def collect_syntax_errors(code: str, limit: int = 40):
    """Return (errors, recovered_code, neutralized_lines).

    errors: list of (line, message_fr) for every syntax error found.
    recovered_code: same number of lines, broken statements replaced so the rest can be analysed.
    neutralized_lines: 1-based line numbers that were replaced (analysis results there are unreliable)."""
    lines = code.split("\n")
    try:
        ast.parse(code)
        return [], code, set()
    except SyntaxError:
        pass
    except (ValueError, RecursionError) as err:
        return [(1, f"Code illisible : {err}")], code, set()
    errors, neutral, attempts = [], set(), {}
    for opener, ch, stmt in _unclosed_brackets(lines):
        errors.append((opener, _translate(f"'{ch}' was never closed")))
        for j in range(opener - 1, stmt - 1):
            neutral.add(j + 1)
            lines[j] = _indent(lines[j]) + "pass" if j == opener - 1 else ""
    for _ in range(limit * 3):
        try:
            ast.parse("\n".join(lines))
            break
        except (ValueError, RecursionError) as err:
            errors.append((1, f"Code illisible : {err}"))
            return errors, code, set()
        except SyntaxError as e:
            ln = min(max(e.lineno or 1, 1), len(lines))
            msg = e.msg or ""
            attempts[ln] = attempts.get(ln, 0) + 1
            report_line, fix_range = ln, [ln]
            opener = re.search(r"on line (\d+)", msg)
            if "expected an indented block" in msg and opener:
                report_line = int(opener.group(1))
                idx = report_line - 1
                lines[idx] = _strip_comment(lines[idx]) + " pass"
                fix_range = []
            elif "expected ':'" in msg and not neutral & {ln}:
                lines[ln - 1] = _strip_comment(lines[ln - 1]) + ":"
                fix_range = []
            elif "unexpected indent" in msg:
                lines[ln - 1] = _prev_indent(lines, ln - 1) + lines[ln - 1].lstrip()
                fix_range = []
            elif "unindent does not match" in msg:
                cur = len(_indent(lines[ln - 1]).expandtabs(4))
                cands = sorted({len(_indent(x).expandtabs(4)) for x in lines[:ln - 1] if x.strip()
                                and len(_indent(x).expandtabs(4)) < cur}) or [0]
                lines[ln - 1] = " " * cands[-1] + lines[ln - 1].lstrip()
                fix_range = []
            elif "unterminated triple-quoted" in msg:
                for j in range(ln - 1, len(lines)):
                    neutral.add(j + 1)
                    lines[j] = "pass" if j == ln - 1 else ""
                fix_range = []
            elif "was never closed" in msg:
                end = next((j for j in range(ln, len(lines))
                            if lines[j].strip() and not lines[j][0].isspace() and _STMT_START.match(lines[j])), len(lines))
                for j in range(ln - 1, end):
                    neutral.add(j + 1)
                    lines[j] = _replacement(lines[j]) if j == ln - 1 else ""
                fix_range = []
            elif attempts[ln] > 1:
                lines[ln - 1] = ""
            else:
                lines[ln - 1] = _replacement(lines[ln - 1])
            for j in fix_range:
                neutral.add(j)
            if not any(l == report_line for l, _m in errors):
                errors.append((report_line, _translate(msg)))
            if len(errors) >= limit:
                break
    else:
        pass
    return errors, "\n".join(lines), neutral
=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
