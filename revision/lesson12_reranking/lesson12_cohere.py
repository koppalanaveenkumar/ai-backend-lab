import os
import time
import cohere
from dotenv import load_dotenv

load_dotenv()
co = cohere.ClientV2(api_key=os.environ["COHERE_API_KEY"], timeout=30)

chunks = [
    "This Agreement replaces the earlier Distribution Agreement dated March 3, 2009 between the parties.",
    "This Distribution Agreement is entered into as of May 1, 2012 by and between Alpha Foods and Beta Traders.",
    "This Agreement was amended on July 15, 2014 to add two new territories.",
    "The agreement will end five years after the date it was signed, unless renewed.",
    "Either party may terminate this Agreement by giving 60 days written notice.",
    "Payment is due within 30 days of the invoice date.",
]
question = "When did this agreement start?"


start = time.perf_counter()
response = co.rerank(model="rerank-v5.0-pro", query=question, documents=chunks)
print("Rerank seconds:", time.perf_counter() - start)

for item in response.results:
    print(item.relevance_score, chunks[item.index])
