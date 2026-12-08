import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
SQS_ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:9324")
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production")
MODEL_CACHE = os.getenv("MODEL_CACHE", "models")
API_URL = os.getenv("API_URL", "http://localhost:8000")
MIN_SIMILARITY = float(os.getenv("MIN_SIMILARITY", "0.35"))
MIN_RERANK_SCORE = float(os.getenv("MIN_RERANK_SCORE", "-10.5"))
MULTI_QUERY = os.getenv("MULTI_QUERY", "0") == "1"  # off by default
