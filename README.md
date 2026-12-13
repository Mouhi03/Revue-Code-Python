# PyMentor - Assistant intelligent de revue de code Python (Flask)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py            # then open http://127.0.0.1:5000
pytest -q
```
AI engine (sidebar): paste an Anthropic API key to use Claude. Leave it empty to use Ollama on
localhost:11434 (`ollama pull llama3.2`, then `ollama serve`). If neither is available, the app falls
back to local ast + Ruff analysis. Set `PORT` to change the port.
