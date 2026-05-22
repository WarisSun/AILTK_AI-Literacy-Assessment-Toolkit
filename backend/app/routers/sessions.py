"""测评会话相关接口。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Item, Response, ScaleVersion, TestSession
from ..narrator import build_rule_narrative, enhance_with_llm
from ..schemas import (
    DimensionOut,
    ItemOut,
    ScaleOut,
    SessionStartRequest,
    SessionStartResponse,
    SessionSubmitRequest,
)
from ..scoring import compute_scores
from .scales import _scale_to_out
from .reports import build_report_payload, upsert_report


router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("/start", response_model=SessionStartResponse)
def start_session(req: SessionStartRequest, db: Session = Depends(get_db)):
    sv = (
        db.query(ScaleVersion)
        .filter(ScaleVersion.role_type == req.role, ScaleVersion.is_official == True)
        .order_by(ScaleVersion.created_at.desc())
        .first()
    )
    if sv is None:
        raise HTTPException(status_code=404, detail="scale not found")

    session = TestSession(
        scale_version_id=sv.id,
        role_at_test=req.role,
        status="in_progress",
        started_at=datetime.utcnow(),
        consent_version=req.consent_version,
        demo_info=req.demo_info or {},
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return SessionStartResponse(session_id=session.id, scale=_scale_to_out(sv))


def _quality_check(answers: list[dict], total_items: int) -> str:
    flags: list[str] = []
    if total_items and len(answers) < settings.MIN_VALID_RESPONSE_RATIO * total_items:
        flags.append("missing_too_many")
    if answers:
        scores = [a["score"] for a in answers]
        same_ratio = max(scores.count(v) for v in set(scores)) / len(scores)
        if same_ratio > 0.8:
            flags.append("straightline_risk")
    return ",".join(flags)


@router.post("/{session_id}/submit")
def submit_session(session_id: str, req: SessionSubmitRequest, db: Session = Depends(get_db)):
    session = db.get(TestSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    if session.status == "submitted":
        raise HTTPException(status_code=400, detail="session already submitted")

    sv = db.get(ScaleVersion, session.scale_version_id)
    if sv is None:
        raise HTTPException(status_code=500, detail="scale version missing")
    valid_item_ids = {i.id for d in sv.dimensions for i in d.items}
    total_items = len(valid_item_ids)

    db.query(Response).filter(Response.session_id == session.id).delete()

    payload: list[dict] = []
    for ans in req.answers:
        if ans.item_id not in valid_item_ids:
            continue
        db.add(
            Response(
                session_id=session.id,
                item_id=ans.item_id,
                score_raw=ans.score,
                answered_at=datetime.utcnow(),
            )
        )
        payload.append({"item_id": ans.item_id, "score": ans.score})

    quality_flag = _quality_check(payload, total_items)
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    session.duration_sec = req.duration_sec
    session.quality_flag = quality_flag
    db.flush()

    scores = compute_scores(db, session)

    narrative = build_rule_narrative(
        role=session.role_at_test,
        dimension_scores=scores["dimension_scores"],
        overall=scores["overall"],
        quality_flag=quality_flag,
    )
    narrative = enhance_with_llm(
        narrative,
        role=session.role_at_test,
        dimension_scores=scores["dimension_scores"],
        overall=scores["overall"],
    )

    report_payload = build_report_payload(session, scores, narrative)
    upsert_report(db, session.id, report_payload, narrative.get("source", "rule"))

    db.commit()
    return {"session_id": session.id, "status": "submitted"}
