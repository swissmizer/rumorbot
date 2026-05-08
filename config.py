from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Anthropic
    anthropic_api_key: str
    anthropic_model: str = "claude-sonnet-4-6"

    # Twilio
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str  # E.164 format, e.g. +14155552671

    # Affinity
    affinity_api_key: str
    affinity_base_url: str = "https://api.affinity.co"

    # Parallel.ai
    parallel_api_key: str
    parallel_base_url: str = "https://api.parallel.ai"

    # Slack
    slack_bot_token: str  # xoxb-...
    slack_rumormill_channel: str = "rumormill"

    # Index team config: comma-separated Slack emails for team members
    # Used as fallback if Affinity lookup fails
    index_team_emails: str = ""

    # Service
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False


settings = Settings()
