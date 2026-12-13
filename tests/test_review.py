import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from analyzer.metrics import analyze_metrics
from analyzer.security import redact_secrets, validate_upload
from analyzer.syntax_checker import check_syntax
from pipeline import review

S = pathlib.Path(__file__).parent / "samples"


def read(name):
    return (S / name).read_text(encoding="utf-8")


def rules(code):
    return {i.rule for i in analyze_metrics(code)}


def test_syntax_error_detected():
    assert check_syntax(read("syntax_error.py"))[0] == 1


def test_good_code_has_no_issues():
    r = review(read("good.py"), use_ai=False)
    assert r["issues"] == [] and r["grade"] == "A"


def test_bad_names_and_unused():
    assert {"AST-NAME", "F841"} <= rules(read("bad_names.py"))


def test_duplicates_bare_except_eval():
    assert {"AST-DUP", "AST-BARE", "AST-EVAL"} <= rules(read("long_dup.py"))


def test_empty_file():
    assert "error" in review(read("empty.py"))


def test_upload_validation():
    assert validate_upload("a.txt", b"x")[1]
    assert validate_upload("a.py", b"x" * 400_000)[1]
    assert validate_upload("a.py", b"\x00\x01")[1]
    assert validate_upload("a.py", b"print(1)")[1] is None


def test_secret_redaction():
    assert "hunter2" not in redact_secrets('password = "hunter2"')


def test_review_does_not_execute_code():
    r = review("import os\nos.system('touch /tmp/pwned_by_review')\n")
    assert not pathlib.Path("/tmp/pwned_by_review").exists() and r["issues"] is not None


def test_runtime_errors_are_detected():
    from analyzer.errors import detect_errors
    found = {i.rule for i in detect_errors(read("runtime_errors.py"))}
    expected = {"F821", "F823", "AST-ZERODIV", "AST-INPUT", "AST-ARITY", "AST-UNREACH",
                "AST-SHADOW", "F401", "E711", "AST-SWALLOW"}
    assert expected <= found, expected - found


def test_no_false_critical_on_valid_tricky_code():
    from analyzer.errors import detect_errors
    bad = [i for i in detect_errors(read("clean_tricky.py")) if i.severity != "suggestion"]
    assert bad == [], bad


def test_flask_api():
    import app as web
    c = web.app.test_client()
    assert c.get("/").status_code == 200
    assert c.get("/static/app.js").status_code == 200
    assert "ruff" in c.get("/api/status").get_json()
    r = c.post("/api/review", data={"code": read("runtime_errors.py"), "use_ai": "false"})
    d = r.get_json()
    assert r.status_code == 200 and d["engine"] == "Analyse locale" and d["report_md"] and d["issues"][0]["rule"]
    assert c.post("/api/review", data={"code": "   "}).status_code == 400
    import io
    bad = c.post("/api/review", data={"file": (io.BytesIO(b"x"), "notes.txt")}, content_type="multipart/form-data")
    assert bad.status_code == 400
    ok = c.post("/api/review", data={"file": (io.BytesIO(b"def f(:\n  pass"), "a.py"), "use_ai": "false"},
                content_type="multipart/form-data")
    assert ok.status_code == 200 and ok.get_json()["issues"][0]["rule"] == "SYNTAX"
    assert "default-src 'self'" in c.get("/").headers["Content-Security-Policy"]
