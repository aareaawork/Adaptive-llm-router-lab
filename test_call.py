from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq()  # reads GROQ_API_KEY from .env automatically

response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[{"role": "user", "content": "What is the capital of France? One sentence."}],
    max_tokens=1500,
)

print(response.choices[0].message.content)