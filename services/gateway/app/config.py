import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    vision_url: str = os.getenv("VISION_URL", "http://vision:8000")
    policy_url: str = os.getenv("POLICY_URL", "http://policy:8000")
    decision_url: str = os.getenv("DECISION_URL", "http://decision:8000")
    database_url: str = os.getenv("DATABASE_URL", "postgresql://ajeer:ajeer@db:5432/ajeer")
    photo_dir: str = os.getenv("PHOTO_DIR", "/data/photos")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me")


settings = Settings()
