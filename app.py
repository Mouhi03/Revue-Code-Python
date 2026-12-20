"""PyMentor - Flask backend. Run:  python app.py  then open http://127.0.0.1:5000"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

REQUIRED = ["service.py", "pipeline.py", "analyzer/errors.py", "analyzer/metrics.py", "analyzer/linter.py",
<<<<<<< HEAD
            "analyzer/security.py", "analyzer/syntax_checker.py", "analyzer/models.py", "analyzer/extra.py",
            "ai/explainer.py", "ai/providers.py", "ai/prompts.py", "report/builder.py", "static/index.html", "static/app.js", "static/style.css"]
=======
            "analyzer/security.py", "analyzer/syntax_checker.py", "analyzer/models.py", "ai/explainer.py",
            "ai/prompts.py", "report/builder.py", "static/index.html", "static/app.js", "static/style.css"]
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
_missing = [f for f in REQUIRED if not os.path.exists(os.path.join(HERE, f))]
if _missing:
    sys.exit("Fichiers manquants dans " + HERE + " :\n  - " + "\n  - ".join(_missing) +
             "\nExtrayez le zip COMPLET dans un dossier vide, puis relancez : python app.py")

from flask import Flask, jsonify, request, send_from_directory  # noqa: E402

import service  # noqa: E402

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 600 * 1024


@app.after_request
def secure_headers(resp):
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; "
                                               "style-src 'self'; script-src 'self'; frame-ancestors 'none'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/status")
def status():
    return jsonify(service.status())


@app.get("/api/ollama/models")
def ollama_models():
    return jsonify(service.list_models(request.args.get("host", "")))


<<<<<<< HEAD
@app.post("/api/models")
def provider_models():
    return jsonify(service.list_provider_models(request.form))


=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
@app.post("/api/review")
def api_review():
    f = request.files.get("file")
    file = (f.filename, f.read()) if f and f.filename else None
    payload, code = service.run_review(request.form, file)
    return jsonify(payload), code


@app.errorhandler(413)
def too_large(_):
    return jsonify({"error": "Requête trop volumineuse (max 600 Ko)."}), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
