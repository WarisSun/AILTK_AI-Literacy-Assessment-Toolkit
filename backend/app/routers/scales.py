"""量表相关接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ScaleVersion
from ..schemas import DimensionOut, ItemOut, ScaleBrief, ScaleOut


router = APIRouter(prefix="/api/scales", tags=["scales"])


def _scale_to_out(sv: ScaleVersion) -> ScaleOut:
    dims = []
    total = 0
    for d in sv.dimensions:
        items = [
            ItemOut(id=i.id, item_code=i.item_code, stem=i.stem, sort_order=i.sort_order)
            for i in d.items
        ]
        total += len(items)
        dims.append(
            DimensionOut(
                code=d.code,
                name=d.name,
                subtitle=d.subtitle,
                sort_order=d.sort_order,
                is_common_core=d.is_common_core,
                items=items,
            )
        )
    return ScaleOut(
        id=sv.id,
        scale_code=sv.scale_code,
        version_code=sv.version_code,
        role_type=sv.role_type,  # type: ignore
        title=sv.title,
        description=sv.description,
        response_labels=sv.response_labels,
        dimensions=dims,
        total_items=total,
    )


@router.get("", response_model=list[ScaleBrief])
def list_scales(db: Session = Depends(get_db)):
    rows = db.query(ScaleVersion).filter(ScaleVersion.is_official == True).all()
    out = []
    for sv in rows:
        total = sum(len(d.items) for d in sv.dimensions)
        out.append(
            ScaleBrief(
                id=sv.id,
                scale_code=sv.scale_code,
                version_code=sv.version_code,
                role_type=sv.role_type,
                title=sv.title,
                total_items=total,
            )
        )
    return out


@router.get("/by-role/{role}", response_model=ScaleOut)
def get_scale_by_role(role: str, db: Session = Depends(get_db)):
    if role not in ("teacher", "student"):
        raise HTTPException(status_code=400, detail="role must be teacher or student")
    sv = (
        db.query(ScaleVersion)
        .filter(ScaleVersion.role_type == role, ScaleVersion.is_official == True)
        .order_by(ScaleVersion.created_at.desc())
        .first()
    )
    if sv is None:
        raise HTTPException(status_code=404, detail="scale not found")
    return _scale_to_out(sv)
