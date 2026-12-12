from typing import Optional
from app.config import settings


def get_available_providers():
    groq_enabled = bool(
        settings.PROVIDER_A_API_KEY
        and settings.PROVIDER_A_BASE_URL
    )

    return {
        "provider_a": {
            "name": "Groq",
            "enabled": groq_enabled,
            "models": (
                [settings.PROVIDER_A_MODEL]
                if groq_enabled else []
            )
        },
        "provider_b": {
            "name": "Provider B",
            "enabled": False,
            "models": []
        }
    }


def select_provider(
    message: str,
    mode: str = "auto",
    preferred_provider: Optional[str] = None
):
    providers = get_available_providers()

    if mode == "manual":
        if preferred_provider not in providers:
            raise ValueError("Unknown AI provider")

        if not providers[preferred_provider]["enabled"]:
            raise ValueError("Selected AI provider is not configured")

        return preferred_provider

    if mode != "auto":
        raise ValueError("Invalid routing mode")

    for provider_id, details in providers.items():
        if details["enabled"]:
            return provider_id

    raise ValueError("No AI providers are configured")
