FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --shell /bin/sh appuser

COPY --chown=appuser:appuser . .
RUN chown appuser:appuser /app

USER appuser

CMD ["python", "run.py"]
