from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, loaded from environment / .env file."""

    # Which LLM backend to use: "openai" or "groq".
    llm_provider: str = "openai"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Groq
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    currency: str = "CAD"
    market: str = "Greater Toronto Area (GTA), Canada"

    # Networking (useful behind corporate proxies / SSL inspection).
    # e.g. http://user:pass@proxy.company.com:8080
    https_proxy: str = ""
    # Path to a corporate CA bundle (.pem) if your network does SSL inspection.
    ssl_cert_file: str = ""
    # Last resort only: disable TLS verification (insecure).
    ssl_verify: bool = True
    # Seconds before an LLM request times out (decomposition can take a while).
    request_timeout: float = 90.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
