import os
import requests
from dotenv import load_dotenv

load_dotenv()

name = "nvidia/nemotron-3.5-rerank-1b"
url = "https://ai.api.nvidia.com/v1/retrieval/" + name + "/reranking"
headers = {
    "Authorization": "Bearer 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",
    "Accept": "application/json",
}
body = {
    "model": name,
    "query": {"text": "Can I throw away the packing?"},
    "passages": [{"text": "Keep the original box."}, {"text": "Order paid by UPI."}],
}

response = requests.post(url, headers=headers, json=body, timeout=60)
print("Status:", response.status_code)
print(response.text)
