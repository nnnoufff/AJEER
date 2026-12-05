import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"


settings = Settings()
