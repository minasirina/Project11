from functools import lru_cache
from pathlib import Path
from typing import Tuple

from pydantic import BaseModel


class Settings(BaseModel):
    """Runtime settings for the RID System."""

    app_name: str = "RID System"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    activation_dti_threshold: float = 0.60
    owner_match_threshold: float = 0.50
    max_monthly_rent_amd: float = 300_000.0
    min_rental_history_months: int = 6
    max_payment_day_deviation: float = 7.0
    max_amount_variation: float = 0.10
    fraud_review_threshold: float = 0.40
    audit_log_dir: Path = Path("data/audit_logs")
    claude_model: str = "claude-sonnet-4-20250514"
    supported_languages: Tuple[str, ...] = ("hy", "ru", "en")


@lru_cache
def get_settings() -> Settings:
    return Settings()
