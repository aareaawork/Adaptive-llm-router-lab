from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq()

PROMPT = """You are grading an answer to a question.

Question: What is the capital of Australia?
Reference (what a correct answer should contain): Canberra
Answer to grade: Sydney

Score the answer from 1 to 5 for correctness and completeness compared to the reference:
5 = fully correct and complete
1 = wrong or empty
Ignore style and length. Reply with ONLY the single digit."""

resp = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[{"role": "user", "content": PROMPT}],
    max_tokens=1000,
)
print(resp.choices[0].message.content)