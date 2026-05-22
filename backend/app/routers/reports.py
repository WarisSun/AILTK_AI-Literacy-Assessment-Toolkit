"""报告相关接口与报告构建辅助函数。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Report, ScaleVersion, TestSession
from ..schemas import ReportOut


router = APIRouter(prefix="/api/reports", tags=["reports"])


DISCLAIMER = (
    "本报告基于五点 Likert 自评量表，由规则引擎计算得分。报告叙述可能由大模型辅助改写，"
    "但不参与评分。结果仅作为发展性反馈，不作为奖惩、聘任、处分、录用等唯一决策依据。"
)


def build_report_payload(
    session: TestSession,
    scores: dict,
    narrative: dict,
) -> dict:
    sv = session.scale_version_id
    scale_code = None
    version_code = None
    if session.scale_version is not None:
        scale_code = session.scale_version.scale_code
        version_code = session.scale_version.version_code

    return {
        "session_id": session.id,
        "role": session.role_at_test,
        "scale_code": scale_code,
        "version_code": version_code,
        "submitted_at": session.submitted_at.isoformat() if session.submitted_at else None,
        "duration_sec": session.duration_sec,
        "quality_flag": session.quality_flag,
        "dimension_scores": scores["dimension_scores"],
        "overall": scores["overall"],
        "narrative": narrative,
        "thresholds": settings.LEVEL_THRESHOLDS,
        "level_names": settings.LEVEL_NAMES,
        "disclaimer": DISCLAIMER,
    }


def upsert_report(db: Session, session_id: str, payload: dict, source: str) -> Report:
    existing = db.query(Report).filter(Report.session_id == session_id).first()
    if existing:
        existing.report_json = payload
        existing.narrative_source = source
        return existing
    rep = Report(session_id=session_id, report_json=payload, narrative_source=source)
    db.add(rep)
    return rep


@router.get("/{session_id}", response_model=ReportOut)
def get_report(session_id: str, db: Session = Depends(get_db)):
    rep = db.query(Report).filter(Report.session_id == session_id).first()
    if rep is None:
        raise HTTPException(status_code=404, detail="report not ready, please submit first")
    return rep.report_json
