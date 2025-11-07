from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_SERVICE_KEY: str
    REDIS_URL: str
    OLLAMA_HOST: str
    EMBEDDING_MODEL_NAME: str
    LLM_NAME: str

    class Config:
        env_file = ".env"

try:
    settings = Settings()
    print("Settings loaded successfully.")
except Exception as e:
    print(f"Error loading settings: {e}")
    exit(1)