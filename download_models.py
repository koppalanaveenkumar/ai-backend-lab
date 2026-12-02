import os
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

cache = os.getenv("MODEL_CACHE", "models")
TextEmbedding(cache_dir=cache)
TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2", cache_dir=cache)
print("models ready")
