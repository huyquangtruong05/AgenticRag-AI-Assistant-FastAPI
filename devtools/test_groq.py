
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing in .env")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1"
)

response = client.chat.completions.create(
    model=os.getenv(
        "GROQ_CHAT_MODEL",
        "openai/gpt-oss-120b"
    ),
    messages=[
        {
            "role": "user",
            "content": "Reply with: Groq API is working!"
        }
    ],
    temperature=0.2,
    max_tokens=100
)

print("Groq API connection successful!")
print(response.choices[0].message.content)
