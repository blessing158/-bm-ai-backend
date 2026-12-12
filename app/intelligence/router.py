
from typing import Optional


AVAILABLE_PROVIDERS = {
    "provider_a": {
        "name": "Provider A",
        "enabled": False,
        "models": []
    },
    "provider_b": {
        "name": "Provider B",
        "enabled": False,
        "models": []
    }
}


def get_available_providers():
    return AVAILABLE_PROVIDERS


def select_provider(
    message: str,
    mode: str = "auto",
    preferred_provider: Optional[str] = None
):
    if mode == "manual":
        if preferred_provider not in AVAILABLE_PROVIDERS:
            raise ValueError("Unknown AI provider")

        if not AVAILABLE_PROVIDERS[preferred_provider]["enabled"]:
            raise ValueError("Selected AI provider is not configured")

        return preferred_provider

    message_length = len(message.strip())

    if message_length > 1000:
        return "provider_b"

    return "provider_a"
          
