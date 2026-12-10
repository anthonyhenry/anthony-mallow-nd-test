
import os
from groq import Groq


def get_groq_client():
    """Create and return a Groq API client."""

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY was not found.")

    return Groq(api_key=api_key)


def get_llm_response(messages):
    """Send a conversation to Groq and return its response."""

    client = get_groq_client()

    model = os.getenv("GROQ_MODEL")

    if not model:
        raise ValueError("GROQ_MODEL was not found.")

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.7
    )

    return response.choices[0].message.content