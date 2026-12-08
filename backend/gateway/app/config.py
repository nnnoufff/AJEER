import os


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    vision_url: str = os.getenv("VISION_URL", "http://vision:8000")
    policy_url: str = os.getenv("POLICY_URL", "http://policy:8000")
    decision_url: str = os.getenv("DECISION_URL", "http://decision:8000")
    database_url: str = os.getenv("DATABASE_URL", "postgresql://ajeer:ajeer@db:5432/ajeer")
    photo_dir: str = os.getenv("PHOTO_DIR", "/data/photos")
    # Also keep each photo's bytes in the database, and restore a missing file from it. For hosts without a lasting
    # disk (Hugging Face Space): the database (e.g. Neon Postgres) outlives the container.
    photo_db_copy: bool = os.getenv("PHOTO_DB_COPY", "false").lower() == "true"
    # Ask AJEER runs on the OpenAI API. The only LLM in AJEER: the policy service answers without one.
    # No key = the agent answers from the policy search alone (quoted clause or "ask the office").
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "") or "gpt-4.1-mini"
    agent_max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "5"))
    # Scopes of the TGA violation tables in the policy service (backend/policy/README.md, ingest.py)
    tga_scopes: list[str] = [s for s in os.getenv("TGA_SCOPES", "REG-TGA-VIOL-PRIVATE,REG-TGA-VIOL-APPS").split(",") if s]
    # Scopes of the two TGA rental regulations (the articles themselves, not the violation tables). Empty in the policy
    # index until Member 2 ingests them: the agent then says the rule was not found.
    tga_rule_scopes: list[str] = [s for s in os.getenv("TGA_RULE_SCOPES", "REG-TGA-PRIVATE").split(",") if s]
    # Missing fuel when the office's policy gives no price: today's petrol 91 price (Aramco monthly price, SAR per litre).
    # Update it when Aramco announces a new price (FUEL_PRICE_SAR_PER_LITRE). 2.18 = December 2026.
    fuel_price_sar_per_litre: float = float(os.getenv("FUEL_PRICE_SAR_PER_LITRE", "2.18"))
    fuel_price_label: str = os.getenv("FUEL_PRICE_LABEL", "بنزين 91، سعر أرامكو لشهر ديسمبر 2026")
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me")
    # Sites allowed to call the gateway from a browser, comma-separated (e.g. the Vercel address). Empty = any site,
    # which is fine locally; set it in the deployment.
    cors_origins: list[str] = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    # First password of the seeded office logins (catalog.json). Empty = no office login is seeded.
    seed_office_password: str = os.getenv("SEED_OFFICE_PASSWORD", "")


settings = Settings()
