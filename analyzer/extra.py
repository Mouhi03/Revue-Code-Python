"""Additional static checks for errors that crash at run time (AttributeError, IndexError, KeyError,
ValueError, TypeError, infinite recursion/loops...). Pure AST analysis: the code is never executed.

Most checks reason about variables that are assigned exactly once to a literal, which keeps the
false-positive rate very low."""
import ast
import operator

from .models import Issue

FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
NUM = (int, float)
MUTATORS = {"append", "extend", "insert", "pop", "remove", "clear", "sort", "reverse", "update",
            "setdefault", "popitem", "add", "discard", "__setitem__", "__delitem__"}
STR_PURE = {"upper", "lower", "strip", "lstrip", "rstrip", "replace", "title", "capitalize",
            "swapcase", "casefold", "encode", "format", "join", "center", "ljust", "rjust", "zfill"}
PURE_BUILTINS = {"sorted", "len", "abs", "round", "min", "max", "sum", "str", "int", "float", "list",
                 "tuple", "set", "dict", "reversed", "enumerate", "zip", "bool"}
SAFE_CALLS = {"print", "len", "str", "int", "float", "abs", "round", "min", "max", "sum", "repr", "format",
              "type", "isinstance", "bool", "sorted", "range"}
TYPE_NAMES = {str: "str", int: "int", float: "float", list: "list", dict: "dict", set: "set", tuple: "tuple"}


def _literal_type(node):
    if isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            return int
        if isinstance(v, (str, int, float)):
            return type(v)
        return None
    if isinstance(node, (ast.List, ast.ListComp)):
        return list
    if isinstance(node, (ast.Dict, ast.DictComp)):
        return dict
    if isinstance(node, (ast.Set, ast.SetComp)):
        return set
    if isinstance(node, ast.Tuple):
        return tuple
    if isinstance(node, ast.JoinedStr):
        return str
    return None


def _bindings(tree):
    """name -> number of places that (re)bind it, and names declared global/nonlocal."""
    count, special = {}, set()

    def bump(n):
        count[n] = count.get(n, 0) + 1

    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bump(n.id)
        elif isinstance(n, ast.arg):
            bump(n.arg)
            bump(n.arg)  # a parameter is never "assigned once to a literal"
        elif isinstance(n, FUNCS + (ast.ClassDef,)):
            bump(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bump(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                bump((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            special |= set(n.names)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            bump(n.name)
    return count, special


def _typed_vars(tree):
    """name -> (type, value_node) for names bound exactly once, to a literal."""
    count, special = _bindings(tree)
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            nm = n.targets[0].id
            t = _literal_type(n.value)
            if t and count.get(nm) == 1 and nm not in special:
                out[nm] = (t, n.value)
    return out


def _parents(tree):
    par = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            par[c] = n
    return par


def _only_read_by_subscript(name, tree, par):
    """True if every use of `name` is a plain read (x[i], len(x), for .. in x): nothing can mutate it."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load):
            p = par.get(n)
            ok = (isinstance(p, ast.Subscript) and p.value is n and isinstance(p.ctx, ast.Load)) \
                or (isinstance(p, ast.Call) and isinstance(p.func, ast.Name) and p.func.id in ("len", "print", "sum", "sorted"))\
                or (isinstance(p, (ast.For, ast.comprehension)) and p.iter is n)
            if not ok:
                return False
    return True


def _expr_type(node, typed):
    t = _literal_type(node)
    if t:
        return t
    if isinstance(node, ast.Name) and node.id in typed:
        return typed[node.id][0]
    return None


def _binop_ok(op, a, b):
    if a in NUM and b in NUM:
        return True
    if isinstance(op, ast.Add):
        return a == b and a in (str, list, tuple)
    if isinstance(op, ast.Mult):
        return (a in (str, list, tuple) and b is int) or (b in (str, list, tuple) and a is int)
    if isinstance(op, ast.Mod):
        return a is str
    if isinstance(op, ast.Sub):
        return a is set and b is set
    if isinstance(op, (ast.BitOr, ast.BitAnd)):
        return a == b and a in (set, dict)
    return False


# ---------------------------------------------------------------- attribute / type errors
def _attributes_and_types(tree, code):
    out, typed = [], _typed_vars(tree)
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in typed:
            t = typed[n.value.id][0]
            if not hasattr(t, n.attr):
                out.append(Issue("critique", n.lineno, "AST-ATTR",
                                 f"'{n.value.id}' est de type {TYPE_NAMES[t]} : il n'a pas d'attribut ou de méthode "
                                 f"'{n.attr}' (AttributeError)."))
        elif isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)):
            a, b = _expr_type(n.left, typed), _expr_type(n.right, typed)
            if a and b and not _binop_ok(n.op, a, b):
                sym = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%"}[type(n.op)]
                out.append(Issue("critique", n.lineno, "AST-TYPEERR",
                                 f"Opération impossible : {TYPE_NAMES[a]} {sym} {TYPE_NAMES[b]} (TypeError)."))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("int", "float") \
                and len(n.args) == 1 and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
            try:
                {"int": int, "float": float}[n.func.id](n.args[0].value)
            except ValueError:
                out.append(Issue("critique", n.lineno, "AST-VALUE",
                                 f"{n.func.id}({n.args[0].value!r}) : cette chaîne n'est pas un nombre valide (ValueError)."))
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)) \
                and isinstance(n.right, ast.Name) and n.right.id in typed \
                and isinstance(typed[n.right.id][1], ast.Constant) and typed[n.right.id][1].value == 0:
            out.append(Issue("critique", n.lineno, "AST-ZERODIV",
                             f"Division par '{n.right.id}' qui vaut toujours 0 (ZeroDivisionError)."))
    return out


# ---------------------------------------------------------------- index / key out of range
def _index_and_keys(tree, code):
    out, typed, par = [], _typed_vars(tree), _parents(tree)
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name)
                and n.value.id in typed):
            continue
        t, val = typed[n.value.id]
        name = n.value.id
        key = n.slice
        if isinstance(val, (ast.List, ast.Tuple)) and not any(isinstance(e, ast.Starred) for e in val.elts) \
                and isinstance(key, ast.Constant) and isinstance(key.value, int) and not isinstance(key.value, bool):
            size = len(val.elts)
            if (key.value >= size or key.value < -size) and _only_read_by_subscript(name, tree, par):
                out.append(Issue("critique", n.lineno, "AST-INDEX",
                                 f"Index {key.value} hors limites : '{name}' ne contient que {size} élément(s) (IndexError)."))
        elif isinstance(val, ast.Dict) and isinstance(key, ast.Constant) \
                and all(isinstance(k, ast.Constant) for k in val.keys if k is not None) and None not in val.keys:
            if key.value not in {k.value for k in val.keys} and _only_read_by_subscript(name, tree, par):
                out.append(Issue("critique", n.lineno, "AST-KEY",
                                 f"Clé {key.value!r} absente du dictionnaire '{name}' (KeyError)."))
    return out


# ---------------------------------------------------------------- methods without self
def _methods(tree, code):
    out = []
    for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
        for f in cls.body:
            if isinstance(f, FUNCS) and not f.args.posonlyargs and not f.args.args and not f.args.vararg:
                decos = {getattr(d, "id", getattr(d, "attr", "")) for d in f.decorator_list}
                if not decos & {"staticmethod", "classmethod"} and not (f.name.startswith("__") and f.name.endswith("__") and f.name == "__new__"):
                    out.append(Issue("avertissement", f.lineno, "AST-SELF",
                                     f"La méthode '{f.name}' de la classe '{cls.name}' n'a pas de paramètre 'self' "
                                     f"(TypeError si elle est appelée sur un objet)."))
    return out


# ---------------------------------------------------------------- results used / ignored
def _returns_value(fn):
    for n in ast.walk(fn):
        if isinstance(n, (ast.Return,)) and n.value is not None:
            return True
        if isinstance(n, (ast.Yield, ast.YieldFrom)):
            return True
    return False


def _results(tree, code):
    out = []
    funcs, count = {}, {}
    for n in tree.body:
        if isinstance(n, FUNCS):
            funcs[n.name] = n
            count[n.name] = count.get(n.name, 0) + 1
    typed, par = _typed_vars(tree), _parents(tree)

    def in_try(node):
        while node in par:
            node = par[node]
            if isinstance(node, ast.Try):
                return True
        return False

    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name):
            f = funcs.get(n.value.func.id)
            if f and count[f.name] == 1 and not f.decorator_list and not _returns_value(f) \
                    and not any(isinstance(s, ast.Raise) for s in f.body[-1:]) \
                    and not (len(f.body) == 1 and isinstance(f.body[0], (ast.Pass, ast.Expr)) and not isinstance(f.body[0].value if isinstance(f.body[0], ast.Expr) else None, ast.Call)):
                out.append(Issue("avertissement", n.lineno, "AST-NORETURN",
                                 f"'{f.name}()' ne renvoie aucune valeur (None) mais son résultat est stocké dans une variable."))
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and not in_try(n):
            c = n.value
            if isinstance(c.func, ast.Name) and c.func.id in PURE_BUILTINS:
                out.append(Issue("avertissement", n.lineno, "AST-IGNORED",
                                 f"Le résultat de {c.func.id}() est ignoré : l'appel ne sert à rien tel quel."))
            elif isinstance(c.func, ast.Attribute) and c.func.attr in STR_PURE and isinstance(c.func.value, ast.Name) \
                    and c.func.value.id in typed and typed[c.func.value.id][0] is str:
                out.append(Issue("avertissement", n.lineno, "AST-IGNORED",
                                 f"'{c.func.value.id}.{c.func.attr}()' renvoie une nouvelle chaîne (les chaînes sont "
                                 f"immuables) : affectez le résultat."))
    return out


# ---------------------------------------------------------------- recursion / loops
def _guarded_loops(tree):
    """Loops inside a try/except: they may legitimately end through an exception."""
    return {w for t in ast.walk(tree) if isinstance(t, ast.Try) and t.handlers
            for s in t.body for w in ast.walk(s) if isinstance(w, ast.While)}


def _loops_and_recursion(tree, code):
    out = []
    count, special = _bindings(tree)
    methods = {m for c in ast.walk(tree) if isinstance(c, ast.ClassDef) for m in c.body}
    guarded = _guarded_loops(tree)
    for f in (n for n in ast.walk(tree) if isinstance(n, FUNCS)):
        if f in methods or count.get(f.name, 0) != 1 or f.name in special:
            continue
        inner = list(ast.walk(f))
        calls_self = any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == f.name
                         for c in inner)
        branching = any(isinstance(c, (ast.If, ast.IfExp, ast.Try, ast.While, ast.For, ast.BoolOp, ast.Raise,
                                       ast.Match, ast.Assert)) for c in inner)
        if calls_self and not branching:
            out.append(Issue("critique", f.lineno, "AST-RECUR",
                             f"'{f.name}' s'appelle elle-même sans aucune condition d'arrêt (RecursionError)."))
    for w in (n for n in ast.walk(tree) if isinstance(n, ast.While)):
        t = w.test
        if isinstance(t, ast.Constant) or w in guarded:
            continue
        tests = list(ast.walk(t))
        if any(isinstance(x, (ast.Call, ast.Attribute, ast.Subscript, ast.NamedExpr, ast.Await)) for x in tests):
            continue
        names = {x.id for x in tests if isinstance(x, ast.Name)}
        if not names:
            continue
        body = [x for s in w.body for x in ast.walk(s)]
        stored = {x.id for x in body if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
        used_in_call = any(isinstance(c, ast.Call) and not (isinstance(c.func, ast.Name) and c.func.id in SAFE_CALLS)
                           and names & {y.id for y in ast.walk(c) if isinstance(y, ast.Name)} for c in body)
        leaves = any(isinstance(x, (ast.Break, ast.Return, ast.Raise, ast.Yield, ast.YieldFrom, ast.Global, ast.Nonlocal))
                     or (isinstance(x, ast.Call) and getattr(x.func, "id", getattr(x.func, "attr", "")) in ("exit", "quit", "_exit"))
                     for x in body)
        if not (names & stored) and not used_in_call and not leaves:
            out.append(Issue("avertissement", w.lineno, "AST-INFLOOP",
                             f"La condition du 'while' ne dépend que de {', '.join(sorted(names))}, jamais modifié dans la boucle : "
                             f"boucle infinie probable."))
    return out


CHECKS = (_attributes_and_types, _index_and_keys, _methods, _results, _loops_and_recursion)


def check_all(tree, code):
    out = []
    for chk in CHECKS:
        try:
            out += chk(tree, code)
        except Exception:  # a buggy check must never break the whole review
            continue
    return out
