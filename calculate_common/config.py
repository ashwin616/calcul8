from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Microsoft Graph / Azure AD app (for app-only or delegated auth)
    MS_TENANT_ID: str = ""
    MS_CLIENT_ID: str = ""
    MS_CLIENT_SECRET: str = ""

    # OpenAI Router / LangGraph
    OPENAI_ROUTER_URL: str = "https://openrouter.ai/api/v1/chat/completions"
    OPENAI_ROUTER_KEY: str = ""
    LLM_MODEL: str = "anthropic/claude-3.5-sonnet"

    # Agent settings
    POLL_INTERVAL_SECONDS: int = 10
    GRAPH_SCOPE: str = "https://graph.microsoft.com/.default"
    SENT_MAIL_FOLDER: str = "SentItems"
    INBOX_MAIL_FOLDER: str = "inbox"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
