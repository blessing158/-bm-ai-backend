
import httpx

from app.config import settings


async def generate_response(messages: list[dict]) -> dict:

    api_key = settings.PROVIDER_A_API_KEY
    base_url = settings.PROVIDER_A_BASE_URL
    model = settings.PROVIDER_A_MODEL

    if not api_key:
        raise RuntimeError("Groq API key is not configured.")

    if not base_url or not model:
        raise RuntimeError("Groq provider configuration is incomplete.")

    url = base_url.rstrip("/") + "/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_completion_tokens": 1024,
        "stream": False
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:

            response = await client.post(
                url,
                headers=headers,
                json=payload
            )

            response.raise_for_status()

            data = response.json()

            choices = data.get("choices", [])

            if not choices:
                raise RuntimeError("Groq returned no response.")

            content = choices[0]["message"]["content"]

            if not content:
                raise RuntimeError("Groq returned an empty response.")

            return {
                "content": content,
                "model": data.get("model", model)
            }

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            f"Groq API request failed with status {error.response.status_code}."
        ) from error

    except httpx.RequestError as error:
        raise RuntimeError(
            "Could not connect to the Groq API."
        ) from error
