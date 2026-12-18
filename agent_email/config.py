from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # OpenAI Router / LangGraph
    OPENAI_ROUTER_URL: str = "https://openrouter.ai/api/v1/chat/completions"
    OPENAI_ROUTER_KEY: str = ""
    LLM_MODEL: str = "anthropic/claude-3.5-sonnet"

    # Agent settings
    POLL_INTERVAL_SECONDS: int = 30
    GRAPH_SCOPE: str = "https://graph.microsoft.com/.default"
    MAIL_FOLDER: str = "inbox"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
