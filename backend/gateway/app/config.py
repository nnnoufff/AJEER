import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    vision_url: str = os.getenv("VISION_URL", "http://vision:8000")
    policy_url: str = os.getenv("POLICY_URL", "http://policy:8000")
    decision_url: str = os.getenv("DECISION_URL", "http://decision:8000")
    database_url: str = os.getenv("DATABASE_URL", "postgresql://ajeer:ajeer@db:5432/ajeer")
    photo_dir: str = os.getenv("PHOTO_DIR", "/data/photos")
    # Ask AJEER runs on the OpenAI API. The only LLM in AJEER: the policy service answers without one.
    # No key = the agent answers from the policy search alone (quoted clause or "ask the office").
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "") or "gpt-4o-mini"
    agent_max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "5"))
    # Scopes of the TGA violation tables in the policy service (backend/policy/README.md, ingest.py)
    tga_scopes: list[str] = [s for s in os.getenv("TGA_SCOPES", "REG-TGA-VIOL-PRIVATE,REG-TGA-VIOL-APPS").split(",") if s]
    # Scopes of the two TGA rental regulations (the articles themselves, not the violation tables). Empty in the policy
    # index until Member 2 ingests them: the agent then says the rule was not found.
    tga_rule_scopes: list[str] = [s for s in os.getenv("TGA_RULE_SCOPES", "REG-TGA-PRIVATE,REG-TGA-APPS").split(",") if s]
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me")


settings = Settings()
