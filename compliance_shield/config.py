from typing import Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM API keys
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # Shield API key for authenticating clients calling this service
    shield_api_key: str = "dev-key"

    # Routing
    default_llm_provider: Literal["anthropic", "openai"] = "anthropic"
    anthropic_model: str = "claude-sonnet-4-6"
    openai_model: str = "gpt-4o"

    # Database
    db_path: str = "data/compliance_shield.db"

    # Session store TTL in seconds (5 minutes default)
    session_ttl_seconds: int = 300

    # Multi-tenancy (MVP: single tenant)
    default_tenant_id: str = "default"

    # Input guard — reject prompts longer than this (chars)
    max_prompt_chars: int = 10000

    # URL for Streamlit to reach FastAPI (changes when running in Docker)
    api_base_url: str = "http://localhost:8000"

    # Presidio entity types to detect (all by default)
    pii_entities: list[str] = [
        "PERSON",
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "CREDIT_CARD",
        "US_SSN",
        "US_BANK_NUMBER",
        "MEDICAL_LICENSE",
        "IP_ADDRESS",
        "LOCATION",
        "DATE_TIME",
        "NRP",
        "IBAN_CODE",  # built-in Presidio recognizer (EU banking)
        "AADHAAR",  # custom
        "PAN",  # custom
        "SWIFT_CODE",  # custom (context-gated)
    ]

    @field_validator("anthropic_api_key", "openai_api_key", mode="before")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        return v.strip() if v else v


settings = Settings()
