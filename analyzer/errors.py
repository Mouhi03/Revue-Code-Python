"""Detection of real runtime errors (NameError, UnboundLocalError, TypeError, ZeroDivisionError...)
by static analysis only: the code is parsed, never executed. Works without Ruff."""
import ast
import builtins
import symtable

<<<<<<< HEAD
from . import extra
from .models import Issue

BUILTINS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__builtins__", "__spec__",
                                 "__package__", "__loader__", "__path__", "__class__", "WindowsError"}
=======
from .models import Issue

BUILTINS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__builtins__", "__spec__",
                                 "__package__", "__loader__", "__path__", "__class__"}
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
SCOPES = FUNCS + (ast.ClassDef, ast.Lambda)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
SHADOW_WARN = {"list", "dict", "set", "str", "int", "float", "bool", "tuple", "sum", "max", "min", "len",
               "input", "type", "print", "range", "sorted", "open", "all", "any", "map", "filter", "zip"}
SHADOW_HINT = {"id", "format", "hash", "dir", "vars", "object", "bytes", "next", "iter", "abs", "round"}


def _scope_iter(root):
    """Nodes of one scope, without entering nested functions, classes, lambdas or comprehensions."""
    stack = list(ast.iter_child_nodes(root))[::-1]
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, SCOPES + COMPS):
            stack.extend(list(ast.iter_child_nodes(n))[::-1])


def _num(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
        and not isinstance(node.value, bool)


# ---------------------------------------------------------------- undefined names (NameError)
def _undefined_names(tree, code):
    if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
        return []
    top = symtable.symtable(code, "<code>", "exec")

    def walk(t):
        yield t
        for c in t.get_children():
            yield from walk(c)

    tables = list(walk(top))
    defined = {s.get_name() for s in top.get_symbols()
               if s.is_assigned() or s.is_imported() or s.is_namespace()}
    for t in tables[1:]:
        defined |= {s.get_name() for s in t.get_symbols() if s.is_declared_global() and s.is_assigned()}
    ok = defined | BUILTINS
    by_line = {}
    for n in ast.walk(tree):
        if isinstance(n, SCOPES + COMPS):
            by_line.setdefault(n.lineno, []).append(n)
<<<<<<< HEAD
    out = []
=======
    out, seen = [], set()
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    for t in tables:
        roots = [tree] if t is top else by_line.get(t.get_lineno(), [])
        for s in t.get_symbols():
            name = s.get_name()
<<<<<<< HEAD
            if not (s.is_referenced() and s.is_global() and name not in ok):
                continue
            hits = sorted({n.lineno for r in roots for n in _scope_iter(r)
                           if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)})
            for line in (hits or [t.get_lineno()])[:10]:
                out.append(Issue("critique", line, "F821",
                                 f"Nom '{name}' non défini : NameError à l'exécution (faute de frappe, import ou définition manquants ?)."))
=======
            if not (s.is_referenced() and s.is_global() and name not in ok) or name in seen:
                continue
            seen.add(name)
            line = t.get_lineno()
            for r in roots:
                hit = [n.lineno for n in _scope_iter(r)
                       if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)]
                if hit:
                    line = min(hit)
                    break
            out.append(Issue("critique", line, "F821",
                             f"Nom '{name}' non défini : NameError à l'exécution (faute de frappe, import ou définition manquants ?)."))
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    return out


# ---------------------------------------------------------------- use before assignment
def _visit(n, ev):
    if isinstance(n, ast.Name):
        ev.append((n.id, "store" if isinstance(n.ctx, ast.Store) else "load", n.lineno))
    elif isinstance(n, FUNCS):
        for d in n.decorator_list + n.args.defaults + [d for d in n.args.kw_defaults if d]:
            _visit(d, ev)
        ev.append((n.name, "store", n.lineno))
    elif isinstance(n, ast.ClassDef):
        for d in n.decorator_list + n.bases + [k.value for k in n.keywords]:
            _visit(d, ev)
        ev.append((n.name, "store", n.lineno))
    elif isinstance(n, (ast.Lambda,) + COMPS + (ast.Global, ast.Nonlocal)):
        return
    elif isinstance(n, ast.Assign):
        _visit(n.value, ev)
        for t in n.targets:
            _visit(t, ev)
    elif isinstance(n, ast.AnnAssign):
        if n.value is not None:
            _visit(n.value, ev)
            _visit(n.target, ev)
    elif isinstance(n, ast.AugAssign):
        if isinstance(n.target, ast.Name):
            ev.append((n.target.id, "aug", n.lineno))
            _visit(n.value, ev)
            ev.append((n.target.id, "store", n.lineno))
        else:
            _visit(n.target, ev)
            _visit(n.value, ev)
    elif isinstance(n, (ast.For, ast.AsyncFor)):
        _visit(n.iter, ev)
        _visit(n.target, ev)
        for b in n.body + n.orelse:
            _visit(b, ev)
    elif isinstance(n, (ast.Import, ast.ImportFrom)):
        for a in n.names:
            ev.append(((a.asname or a.name).split(".")[0], "store", n.lineno))
    elif isinstance(n, ast.ExceptHandler):
        if n.type:
            _visit(n.type, ev)
        if n.name:
            ev.append((n.name, "store", n.lineno))
        for b in n.body:
            _visit(b, ev)
    elif isinstance(n, ast.NamedExpr):
        _visit(n.value, ev)
        _visit(n.target, ev)
    elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
        ev.append((n.name, "store", n.lineno))
    else:
        for c in ast.iter_child_nodes(n):
            _visit(c, ev)


def _unbound(tree, code):
    out = []
    scopes = [(tree, tree.body, set(), True)]
    for n in ast.walk(tree):
        if isinstance(n, FUNCS):
            a = n.args
            params = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}
            params |= {x.arg for x in (a.vararg, a.kwarg) if x}
            scopes.append((n, n.body, params, False))
    for root, body, params, is_module in scopes:
        declared = {nm for n in _scope_iter(root) if isinstance(n, (ast.Global, ast.Nonlocal)) for nm in n.names}
        ev = []
        for stmt in body:
            _visit(stmt, ev)
        stored = {nm for nm, k, _ in ev if k == "store"}
        done = set()
        for nm, kind, line in ev:
            if nm in done:
                continue
            done.add(nm)
            if kind == "store" or nm in params or nm in declared or nm not in stored:
                continue
            if is_module and nm in BUILTINS:
                continue
            if kind == "aug" and not is_module:
                out.append(Issue("critique", line, "F823",
                                 f"'{nm}' est modifiée dans la fonction sans être définie localement "
                                 f"(UnboundLocalError) : ajoutez 'global {nm}' ou passez-la en paramètre."))
            else:
                out.append(Issue("critique", line, "F823" if not is_module else "F821",
                                 f"'{nm}' est utilisée avant d'être assignée "
                                 f"({'UnboundLocalError' if not is_module else 'NameError'})."))
    return out


# ---------------------------------------------------------------- wrong call arity
def _arity(tree, code):
    funcs, count = {}, {}
    for n in tree.body:
        if isinstance(n, FUNCS):
            funcs[n.name] = n
            count[n.name] = count.get(n.name, 0) + 1
    rebound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    rebound |= {a.arg for a in ast.walk(tree) if isinstance(a, ast.arg)}
    out = []
    for c in ast.walk(tree):
        if not (isinstance(c, ast.Call) and isinstance(c.func, ast.Name)):
            continue
        nm = c.func.id
        if nm not in funcs or count[nm] != 1 or nm in rebound:
            continue
        if any(isinstance(x, ast.Starred) for x in c.args) or any(k.arg is None for k in c.keywords):
            continue
        a = funcs[nm].args
        pos = a.posonlyargs + a.args
        npos, kw = len(c.args), [k.arg for k in c.keywords]
        names_pos = [p.arg for p in pos[:npos]]
        accepted = {p.arg for p in a.args} | {k.arg for k in a.kwonlyargs}
        required = [p.arg for p in pos[:len(pos) - len(a.defaults)]] + \
                   [k.arg for k, d in zip(a.kwonlyargs, a.kw_defaults) if d is None]
        msg = None
        if npos > len(pos) and not a.vararg:
            msg = f"reçoit {npos} argument(s) positionnel(s) mais en accepte au plus {len(pos)}"
        elif any(k in names_pos for k in kw):
            msg = "reçoit plusieurs valeurs pour un même argument"
        elif [r for r in required if r not in names_pos and r not in kw]:
            miss = [r for r in required if r not in names_pos and r not in kw]
            msg = f"il manque l'argument obligatoire : {', '.join(miss)}"
        elif [k for k in kw if k not in accepted] and not a.kwarg:
            msg = f"argument nommé inconnu : {', '.join(k for k in kw if k not in accepted)}"
        if msg:
            out.append(Issue("critique", c.lineno, "AST-ARITY", f"Appel de '{nm}()' incorrect : {msg} (TypeError)."))
    return out


# ---------------------------------------------------------------- control flow
def _control(tree, code):
    out = []

    def visit(n, in_func, in_loop):
        for c in ast.iter_child_nodes(n):
            if isinstance(c, FUNCS + (ast.Lambda,)):
                visit(c, True, False)
            elif isinstance(c, ast.ClassDef):
                visit(c, False, False)
            elif isinstance(c, (ast.For, ast.AsyncFor, ast.While)):
                visit(c, in_func, True)
            else:
                if isinstance(c, ast.Return) and not in_func:
                    out.append(Issue("critique", c.lineno, "F706", "'return' en dehors d'une fonction (SyntaxError)."))
                if isinstance(c, (ast.Break, ast.Continue)) and not in_loop:
                    out.append(Issue("critique", c.lineno, "F701",
                                     f"'{type(c).__name__.lower()}' en dehors d'une boucle (SyntaxError)."))
                visit(c, in_func, in_loop)

    visit(tree, False, False)
<<<<<<< HEAD
    guarded = extra._guarded_loops(tree)
=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
    for n in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            seq = getattr(n, field, None)
            if isinstance(seq, list):
                for i, s in enumerate(seq[:-1]):
                    if isinstance(s, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                        out.append(Issue("avertissement", seq[i + 1].lineno, "AST-UNREACH",
                                         "Code inatteignable : il suit un return/raise/break/continue."))
                        break
<<<<<<< HEAD
        if isinstance(n, ast.While) and isinstance(n.test, ast.Constant) and n.test.value and n not in guarded:
=======
        if isinstance(n, ast.While) and isinstance(n.test, ast.Constant) and n.test.value:
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
            exits = False
            stack = list(n.body)
            while stack:
                s = stack.pop()
                if isinstance(s, (ast.Return, ast.Raise, ast.Yield, ast.YieldFrom)):
                    exits = True
                elif isinstance(s, ast.Break):
                    exits = True
                elif isinstance(s, ast.Call) and (getattr(s.func, "id", "") in ("exit", "quit")
                                                  or getattr(s.func, "attr", "") in ("exit", "_exit")):
                    exits = True
                if not isinstance(s, FUNCS + (ast.ClassDef, ast.Lambda)):
                    # nested loops own their breaks, but return/raise/exit still leave the outer loop
                    if isinstance(s, (ast.For, ast.While, ast.AsyncFor)):
                        stack.extend(x for x in ast.walk(s) if isinstance(x, (ast.Return, ast.Raise, ast.Call)))
                    else:
                        stack.extend(ast.iter_child_nodes(s))
            if not exits:
                out.append(Issue("avertissement", n.lineno, "AST-INFLOOP",
                                 "Boucle 'while True' sans break, return ni raise : boucle infinie probable."))
    return out


# ---------------------------------------------------------------- expressions
def _expressions(tree, code):
    out = []
    store_count, input_count = {}, {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            store_count[n.id] = store_count.get(n.id, 0) + 1
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "input":
            input_count[n.targets[0].id] = input_count.get(n.targets[0].id, 0) + 1
    inputs = {k for k, v in input_count.items() if store_count.get(k) == v}

    def is_input(x):
        return isinstance(x, ast.Name) and x.id in inputs

    def add(sev, node, rule, msg):
        out.append(Issue(sev, node.lineno, rule, msg))

    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)) and _num(n.right) and n.right.value == 0:
                add("critique", n, "AST-ZERODIV", "Division par zéro (ZeroDivisionError).")
            if isinstance(n.op, ast.Add) and isinstance(n.left, ast.Constant) and isinstance(n.right, ast.Constant):
                kinds = {type(n.left.value), type(n.right.value)}
                if str in kinds and kinds & {int, float}:
                    add("critique", n, "AST-TYPEERR", "Addition d'une chaîne et d'un nombre (TypeError) : utilisez str() ou un f-string.")
            if isinstance(n.op, (ast.Add, ast.Sub, ast.Div, ast.FloorDiv, ast.Pow)) and \
                    ((is_input(n.left) and _num(n.right)) or (is_input(n.right) and _num(n.left))):
                add("critique", n, "AST-INPUT", "input() renvoie une chaîne : convertissez avec int() ou float() avant ce calcul (TypeError).")
        elif isinstance(n, ast.Compare):
            for op, right in zip(n.ops, n.comparators):
                if isinstance(op, (ast.Lt, ast.Gt, ast.LtE, ast.GtE)) and \
                        ((is_input(n.left) and _num(right)) or (is_input(right) and _num(n.left))):
                    add("critique", n, "AST-INPUT", "Comparaison d'une chaîne (input) avec un nombre : convertissez avec int() ou float() (TypeError).")
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant):
                    if right.value is None:
                        add("suggestion", n, "E711", "Comparez à None avec 'is' / 'is not', pas '=='.")
                    elif isinstance(right.value, bool):
                        add("suggestion", n, "E712", "Évitez '== True/False' : utilisez directement la condition.")
                if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(right, ast.Constant) \
                        and isinstance(right.value, (str, int, float, bytes)) and not isinstance(right.value, bool):
                    add("avertissement", n, "F632", "'is' avec un littéral : utilisez '==' (résultat non fiable).")
        elif isinstance(n, ast.ExceptHandler):
            if all(isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) for s in n.body):
                add("avertissement", n, "AST-SWALLOW", "Exception ignorée silencieusement (except ... : pass) : les erreurs deviennent invisibles.")
        elif isinstance(n, (ast.For, ast.AsyncFor)):
            it = n.iter
            if isinstance(it, ast.Call) and getattr(it.func, "id", "") == "range" and len(it.args) == 1 \
                    and isinstance(it.args[0], ast.Call) and getattr(it.args[0].func, "id", "") == "len":
                add("suggestion", n, "AST-RANGELEN", "Parcourez directement la séquence ('for x in seq') ou utilisez enumerate().")
        if isinstance(n, ast.JoinedStr) and not any(isinstance(v, ast.FormattedValue) for v in n.values):
            add("suggestion", n, "F541", "f-string sans aucune expression : retirez le 'f'.")
        # shadowed builtins
        nm = n.id if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) else \
            n.arg if isinstance(n, ast.arg) else n.name if isinstance(n, FUNCS + (ast.ClassDef,)) else None
        if nm in SHADOW_WARN | SHADOW_HINT and ("shadow", nm) not in store_count:
            store_count[("shadow", nm)] = 1
            add("avertissement" if nm in SHADOW_WARN else "suggestion", n, "AST-SHADOW",
                f"Le nom '{nm}' masque une fonction native de Python : renommez-le.")

    # duplicate definitions in the same body
    for n in ast.walk(tree):
        body = getattr(n, "body", None)
        if isinstance(body, list):
            seen = {}
            for s in body:
                if isinstance(s, FUNCS + (ast.ClassDef,)) and not s.decorator_list:
                    if s.name in seen:
                        add("avertissement", s, "F811", f"'{s.name}' est défini plusieurs fois : la première définition est écrasée.")
                    seen[s.name] = s
    return out


def detect_errors(code: str):
    tree = ast.parse(code)
    issues = []
<<<<<<< HEAD
    for check in (_undefined_names, _unbound, _arity, _control, _expressions, extra.check_all):
=======
    for check in (_undefined_names, _unbound, _arity, _control, _expressions):
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
        try:
            issues += check(tree, code)
        except Exception:  # a buggy check must never break the whole review
            continue
    # unused imports
    try:
        loads = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store)}
        exported = {e.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
                    and any(getattr(t, "id", "") == "__all__" for t in n.targets)
                    for e in ast.walk(n.value) if isinstance(e, ast.Constant)}
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)) and not (isinstance(n, ast.ImportFrom) and n.module == "__future__"):
                for a in n.names:
                    bound = (a.asname or a.name).split(".")[0]
                    if bound != "*" and bound not in loads and bound not in exported:
                        issues.append(Issue("avertissement", n.lineno, "F401", f"Import inutilisé : '{a.asname or a.name}'."))
    except Exception:
        pass
    return issues
