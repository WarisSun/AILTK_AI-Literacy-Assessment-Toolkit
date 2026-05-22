"""应用配置。

所有业务阈值都集中在这里，便于试点数据到位后统一调整。
根据 PRD 要求：层级阈值作为"未指定"项，首期使用可配置常量，后续以分位点校准。
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "AILTK 高校师生人工智能素养测评工具包"
    APP_VERSION: str = "0.1.0"

    DATABASE_URL: str = "sqlite:///./ailtk.db"
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    LLM_ENABLED: bool = False
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: str = ""
    LLM_API_BASE: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SEC: int = 10

    LEVEL_THRESHOLDS: list[float] = [50.0, 65.0, 80.0]
    LEVEL_NAMES: list[str] = ["基础感知", "发展应用", "熟练整合", "创新引领"]
    LEVEL_CODES: list[str] = ["L1", "L2", "L3", "L4"]

    MIN_VALID_RESPONSE_RATIO: float = 0.9
    SCALE_SEED_PATH: str = "data/scales.json"


settings = Settings()
