import json
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    jwt_secret_key: str = ""
    admin_email: str = ""
    admin_password: str = ""
    admin_totp_secret: str = ""
    # SEC asks every EDGAR request to name a contact, e.g. "Firm Name ops@firm.com" (D1 US filings)
    sec_user_agent: str = ""
    database_path: str = ""
    enable_alert_worker: bool = True
    alert_eval_interval_s: int = 15
    stream_tick_interval_s: float = 4.0
    cors_origins: str | list[str] = ["http://localhost:3000"]
    api_rate_limit: str = "60/minute"

    @field_validator("cors_origins")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    loaded = json.loads(v)
                    if isinstance(loaded, list):
                        return loaded
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
