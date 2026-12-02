import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    cost_model_path: str = os.getenv("COST_MODEL_PATH", "/data/models/repair-cost.pkl")


settings = Settings()
