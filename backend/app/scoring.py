"""评分引擎。

严格按 PRD 规则：
- 维度原始均分 = 维度有效题得分和 / 有效题数
- 维度标准分 = (均分 − 1) / 4 × 100
- 学生 CCI = AIA/AIK/AIC/AIE 等权平均；SFI = CCI
- 教师 CCI = AIA/AIK/AIC/AIE 等权平均；TFI = 五维等权平均
- 层级阈值来自 config.LEVEL_THRESHOLDS，可根据试点分位点重新标定
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from .config import settings
from .models import Dimension, Item, Response, ScoreRecord, TestSession


COMMON_CORE_CODES = ("AIA", "AIK", "AIC", "AIE")


def _to_level(std_score: float) -> tuple[str, str]:
    thresholds = settings.LEVEL_THRESHOLDS
    codes = settings.LEVEL_CODES
    names = settings.LEVEL_NAMES
    for i, t in enumerate(thresholds):
        if std_score < t:
            return codes[i], names[i]
    return codes[-1], names[-1]


def standardize(raw_mean: float) -> float:
    return round((raw_mean - 1.0) / 4.0 * 100.0, 2)


def compute_scores(db: Session, session: TestSession) -> dict:
    """计算维度分与综合指数，并写入 ScoreRecord。返回结构化分数字典。"""
    responses: list[Response] = session.responses

    items_by_id: dict[str, Item] = {}
    for r in responses:
        if r.item_id not in items_by_id:
            item = db.get(Item, r.item_id)
            if item is not None:
                items_by_id[r.item_id] = item

    dim_code_to_scores: dict[str, list[float]] = {}
    dim_code_to_obj: dict[str, Dimension] = {}

    for r in responses:
        item = items_by_id.get(r.item_id)
        if item is None:
            continue
        dim = item.dimension
        raw = float(r.score_raw)
        if item.reverse_scored:
            raw = 6.0 - raw
        dim_code_to_scores.setdefault(dim.code, []).append(raw)
        dim_code_to_obj[dim.code] = dim

    dimension_scores: list[dict] = []

    db.query(ScoreRecord).filter(ScoreRecord.session_id == session.id).delete()

    for code, scores in dim_code_to_scores.items():
        if not scores:
            continue
        dim = dim_code_to_obj[code]
        raw_mean = sum(scores) / len(scores)
        std = standardize(raw_mean)
        level_code, level_name = _to_level(std)

        dimension_scores.append(
            {
                "code": code,
                "name": dim.name,
                "is_common_core": dim.is_common_core,
                "raw_mean": round(raw_mean, 2),
                "standard_score": std,
                "level_code": level_code,
                "level_name": level_name,
                "sort_order": dim.sort_order,
            }
        )

        db.add(
            ScoreRecord(
                session_id=session.id,
                dimension_code=code,
                score_raw_mean=round(raw_mean, 2),
                score_std=std,
                level_code=level_code,
                level_name=level_name,
            )
        )

    dimension_scores.sort(key=lambda x: x["sort_order"])

    core_scores = [d["standard_score"] for d in dimension_scores if d["code"] in COMMON_CORE_CODES]
    cci = round(sum(core_scores) / len(core_scores), 2) if core_scores else 0.0

    overall: list[dict] = []
    cci_level_code, cci_level_name = _to_level(cci)
    overall.append(
        {
            "indicator": "CCI",
            "name": "共核指数（AIA/AIK/AIC/AIE 等权平均）",
            "score": cci,
            "level_code": cci_level_code,
            "level_name": cci_level_name,
        }
    )
    db.add(
        ScoreRecord(
            session_id=session.id,
            dimension_code="CCI",
            score_raw_mean=0,
            score_std=cci,
            level_code=cci_level_code,
            level_name=cci_level_name,
        )
    )

    if session.role_at_test == "student":
        sfi_level_code, sfi_level_name = _to_level(cci)
        overall.append(
            {
                "indicator": "SFI",
                "name": "学生完整指数",
                "score": cci,
                "level_code": sfi_level_code,
                "level_name": sfi_level_name,
            }
        )
        db.add(
            ScoreRecord(
                session_id=session.id,
                dimension_code="SFI",
                score_raw_mean=0,
                score_std=cci,
                level_code=sfi_level_code,
                level_name=sfi_level_name,
            )
        )
    else:
        all_scores = [d["standard_score"] for d in dimension_scores]
        tfi = round(sum(all_scores) / len(all_scores), 2) if all_scores else 0.0
        tfi_level_code, tfi_level_name = _to_level(tfi)
        overall.append(
            {
                "indicator": "TFI",
                "name": "教师完整指数（五维等权平均）",
                "score": tfi,
                "level_code": tfi_level_code,
                "level_name": tfi_level_name,
            }
        )
        db.add(
            ScoreRecord(
                session_id=session.id,
                dimension_code="TFI",
                score_raw_mean=0,
                score_std=tfi,
                level_code=tfi_level_code,
                level_name=tfi_level_name,
            )
        )

    db.flush()

    return {"dimension_scores": dimension_scores, "overall": overall}
