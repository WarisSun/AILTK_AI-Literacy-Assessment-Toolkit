"""数据库 ORM 模型。

PRD 硬约束：
- scale_versions 为量表版本冻结单；已发布版本不可改，只能复制新版本。
- test_sessions 与 responses 严格绑定 scale_version_id，保证分数可追溯。
- score_records 只写一次，由规则引擎生成；模型叙述只写入 reports.report_json.narrative。
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ScaleVersion(Base):
    __tablename__ = "scale_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scale_code: Mapped[str] = mapped_column(String(32), index=True)
    version_code: Mapped[str] = mapped_column(String(32))
    role_type: Mapped[str] = mapped_column(String(16))  # teacher | student
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text, default="")
    response_labels: Mapped[list] = mapped_column(JSON, default=list)
    is_official: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    dimensions: Mapped[list["Dimension"]] = relationship(
        back_populates="scale_version",
        cascade="all, delete-orphan",
        order_by="Dimension.sort_order",
    )


class Dimension(Base):
    __tablename__ = "dimensions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scale_version_id: Mapped[str] = mapped_column(ForeignKey("scale_versions.id"), index=True)
    code: Mapped[str] = mapped_column(String(16))  # AIA/AIK/AIC/AIE/AIP
    name: Mapped[str] = mapped_column(String(64))
    subtitle: Mapped[str] = mapped_column(String(128), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_common_core: Mapped[bool] = mapped_column(Boolean, default=True)

    scale_version: Mapped[ScaleVersion] = relationship(back_populates="dimensions")
    items: Mapped[list["Item"]] = relationship(
        back_populates="dimension",
        cascade="all, delete-orphan",
        order_by="Item.sort_order",
    )


class Item(Base):
    __tablename__ = "items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dimension_id: Mapped[str] = mapped_column(ForeignKey("dimensions.id"), index=True)
    item_code: Mapped[str] = mapped_column(String(32), unique=True)
    stem: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    reverse_scored: Mapped[bool] = mapped_column(Boolean, default=False)

    dimension: Mapped[Dimension] = relationship(back_populates="items")


class TestSession(Base):
    __tablename__ = "test_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scale_version_id: Mapped[str] = mapped_column(ForeignKey("scale_versions.id"), index=True)
    role_at_test: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="in_progress")  # in_progress/submitted
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quality_flag: Mapped[str] = mapped_column(String(64), default="")
    consent_version: Mapped[str] = mapped_column(String(32), default="v1")
    demo_info: Mapped[dict] = mapped_column(JSON, default=dict)

    responses: Mapped[list["Response"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    scale_version: Mapped["ScaleVersion"] = relationship()


class Response(Base):
    __tablename__ = "responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("test_sessions.id"), index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("items.id"), index=True)
    score_raw: Mapped[float] = mapped_column(Numeric(5, 2))
    answered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped[TestSession] = relationship(back_populates="responses")


class ScoreRecord(Base):
    __tablename__ = "score_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("test_sessions.id"), index=True)
    dimension_code: Mapped[str] = mapped_column(String(16))  # AIA/AIK/AIC/AIE/AIP/CCI/TFI/SFI
    score_raw_mean: Mapped[float] = mapped_column(Numeric(5, 2))
    score_std: Mapped[float] = mapped_column(Numeric(6, 2))
    level_code: Mapped[str] = mapped_column(String(8))
    level_name: Mapped[str] = mapped_column(String(32))
    scoring_version: Mapped[str] = mapped_column(String(32), default="v1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("test_sessions.id"), unique=True, index=True)
    report_json: Mapped[dict] = mapped_column(JSON)
    narrative_source: Mapped[str] = mapped_column(String(16), default="rule")  # rule | rule+llm
    model_version: Mapped[str] = mapped_column(String(64), default="")
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
