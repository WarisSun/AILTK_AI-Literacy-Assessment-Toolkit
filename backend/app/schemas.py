"""Pydantic 请求/响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ItemOut(BaseModel):
    id: str
    item_code: str
    stem: str
    sort_order: int


class DimensionOut(BaseModel):
    code: str
    name: str
    subtitle: str
    sort_order: int
    is_common_core: bool
    items: list[ItemOut]


class ScaleOut(BaseModel):
    id: str
    scale_code: str
    version_code: str
    role_type: Literal["teacher", "student"]
    title: str
    description: str
    response_labels: list[str]
    dimensions: list[DimensionOut]
    total_items: int


class ScaleBrief(BaseModel):
    id: str
    scale_code: str
    version_code: str
    role_type: str
    title: str
    total_items: int


class SessionStartRequest(BaseModel):
    role: Literal["teacher", "student"]
    demo_info: dict = Field(default_factory=dict, description="可选的匿名人口学信息（如学科、年级），不含实名")
    consent_version: str = "v1"


class SessionStartResponse(BaseModel):
    session_id: str
    scale: ScaleOut


class AnswerItem(BaseModel):
    item_id: str
    score: int = Field(ge=1, le=5)


class SessionSubmitRequest(BaseModel):
    answers: list[AnswerItem]
    duration_sec: int | None = None


class DimensionScore(BaseModel):
    code: str
    name: str
    is_common_core: bool
    raw_mean: float
    standard_score: float
    level_code: str
    level_name: str


class OverallScore(BaseModel):
    indicator: str  # CCI / SFI / TFI
    name: str
    score: float
    level_code: str
    level_name: str


class LearningPathItem(BaseModel):
    dimension_code: str
    dimension_name: str
    level_code: str
    level_name: str
    action: str
    eta: str = ""
    category: str = "growth"  # growth | strength | maintain


class ReportNarrative(BaseModel):
    summary: str
    strengths: list[str]
    growth_areas: list[str]
    learning_path: list[str]
    learning_path_items: list[LearningPathItem] = []
    caution_note: str
    source: str  # rule | rule+llm


class ReportOut(BaseModel):
    session_id: str
    role: str
    scale_code: str
    version_code: str
    submitted_at: datetime
    duration_sec: int | None
    quality_flag: str
    dimension_scores: list[DimensionScore]
    overall: list[OverallScore]
    narrative: ReportNarrative
    thresholds: list[float]
    level_names: list[str]
    disclaimer: str
