FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MODEL_CACHE=/models
WORKDIR /app

# 1. packages (cached layer, rebuilt only when requirements change)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. models baked in (cached layer)
COPY download_models.py .
RUN python download_models.py

# 3. your code (changes most often, so it goes last)
COPY . .

# 4. don't run as root
RUN useradd -m appuser && mkdir -p /app/uploads \
    && chown -R appuser /app /models
USER appuser

EXPOSE 8000
CMD ["uvicorn", "rag_app:app", "--host", "0.0.0.0", "--port", "8000"]