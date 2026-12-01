import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    index_dir: str = os.getenv("POLICY_INDEX_DIR", "/data/policy_index")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")


settings = Settings()
