import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq()

SMALL_MODEL = "openai/gpt-oss-20b"   # from list_models.py
BIG_MODEL = "openai/gpt-oss-120b"

questions = [
    "What is the capital of Japan?",
    "Explain why a recursive function without a base case crashes, and how to fix it.",
]

def ask(model, question):
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": question}],
        max_tokens=600,
    )
    latency = time.perf_counter() - start
    answer = response.choices[0].message.content
    return answer, latency

for q in questions:
    print("\nQUESTION:", q)
    for name, model in [("small", SMALL_MODEL), ("big", BIG_MODEL)]:
        answer, latency = ask(model, q)
        print(f"\n[{name}] {latency:.2f}s")
        print((answer or "")[:300])