# Contributing to Fair PR Triage

Thanks for helping. First contributions are welcome here; that is the point of the project.

## Set up

```bash
git clone https://github.com/muhammad-ahmad-io/fair-pr-triage
cd fair-pr-triage
pip install -e ".[dev,train,demo]"
pytest -q
```

The web app lives in `web/` (React + Vite). `cd web && npm install && npm run dev` runs it against a local API started with
`uvicorn fair_pr_triage.app.server:app --port 8000`. `npm run build` writes the production build into the Python package.

## Rules that keep the model honest

- **Never tune on the test set.** Model choice, hyperparameters and thresholds are picked on training data only.
- **Every number in the docs or the UI must come from code that ran.** If you change the model, regenerate
  `results/` and the insights file (`python -m fair_pr_triage.models.export_insights outputs/`).
- **Features must be known when a pull request opens.** Anything that leaks the outcome is a bug.
- **The tool never closes a pull request** and never treats a score as a judgement of a person.
- Secrets (GitHub tokens, API keys) come from environment variables only, never from files in the repository.

## Pull requests

- Keep each pull request to one change and include tests for behaviour changes.
- Run `pytest -q` and, for front-end changes, `npm run build` before opening it.
- Describe what changed and why; link the issue if there is one.

## Reporting a problem

Open an issue with the repository and pull request you scored, what you expected and what you saw.
Do not paste tokens or private repository data.
