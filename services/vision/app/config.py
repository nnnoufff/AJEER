import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    model_path: str = os.getenv("VISION_MODEL_PATH", "/data/models/damage-seg.pt")


settings = Settings()
