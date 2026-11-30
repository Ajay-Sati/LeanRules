"""Phase 1: list the Gemini models this API key can use.

Prints only model names and capabilities, never the key.
"""
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

for m in client.models.list():
    name = m.name
    if "flash" not in name.lower():
        continue
    actions = ",".join(m.supported_actions or [])
    print(f"{name:55s} in={m.input_token_limit} out={m.output_token_limit} thinking={getattr(m, 'thinking', None)} actions={actions}")
