import json
import time
from groq import Groq, RateLimitError, APIConnectionError
from pydantic import ValidationError

from .config import GROQ_API_KEY, MODEL

client  = Groq(api_key = GROQ_API_KEY)

class LLMError(Exception):
    """Raised when LLM fails even after retries"""

def call_llm_json(system_prompt, user_prompt, schema_class, retries = 4):
    schema  = schema_class.model_json_schema()

    full_system_prompt = f"""
        {system_prompt}

        Return ONLY valid JSON matching this schema:
        {schema}
        IMPORTANT:
        Do NOT return the schema itself.
        Do NOT return fields like "properties", "title" or "type".
        Fill the schema with actual information from the text.
    """

    msg_system = {
        "role":"system",
        "content":full_system_prompt
    }
    msg_user = {
        "role":"user",
        "content":user_prompt
    }
    messages = [msg_system, msg_user]

    response_format = {"type": "json_object"}

    last_err = None
    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                response_format=response_format,
                temperature=0
            )
            ans = response.choices[0].message.content
            data = json.loads(ans)
            return schema_class(**data)
        except (RateLimitError, APIConnectionError) as e:
            last_err = e
            time.sleep(2 ** attempt) # wait for 1, 2, 4, 8s

        except (json.JSONDecodeError, ValidationError) as e:
            last_err = e             # bad JSON: try again

    raise LLMError(f"LLM failed after {retries} attempts: {last_err}")