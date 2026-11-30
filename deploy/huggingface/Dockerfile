# Fair PR Triage on Hugging Face Spaces (Docker SDK). Secrets GITHUB_TOKEN and GEMINI_API_KEY are set in the Space settings.
FROM python:3.13-slim
RUN useradd -m -u 1000 user
WORKDIR /app
COPY --chown=user . /app
RUN pip install --no-cache-dir ".[demo]"
USER user
ENV FPT_CACHE_DIR=/tmp/fair-pr-triage-cache PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["uvicorn", "fair_pr_triage.app.server:app", "--host", "0.0.0.0", "--port", "7860", "--proxy-headers"]
