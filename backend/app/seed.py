"""种子数据导入：把 data/scales.json 初始化到数据库。

使用 upsert 语义：
- 若数据库中已存在同 scale_code + version_code 的量表，跳过。
- 若需要修订量表，请创建新的 version_code（不改旧版本），符合 PRD 版本冻结要求。
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine
from .models import Dimension, Item, ScaleVersion


def load_seed_data() -> dict:
    path = Path(settings.SCALE_SEED_PATH)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def seed_db(db: Session) -> None:
    data = load_seed_data()
    for scale_def in data["scales"]:
        exists = (
            db.query(ScaleVersion)
            .filter(
                ScaleVersion.scale_code == scale_def["scale_code"],
                ScaleVersion.version_code == scale_def["version_code"],
            )
            .first()
        )
        if exists:
            continue

        sv = ScaleVersion(
            scale_code=scale_def["scale_code"],
            version_code=scale_def["version_code"],
            role_type=scale_def["role_type"],
            title=scale_def["title"],
            description=scale_def.get("description", ""),
            response_labels=scale_def.get("response_labels", []),
            is_official=True,
        )
        db.add(sv)
        db.flush()

        for dim_def in scale_def["dimensions"]:
            dim = Dimension(
                scale_version_id=sv.id,
                code=dim_def["code"],
                name=dim_def["name"],
                subtitle=dim_def.get("subtitle", ""),
                sort_order=dim_def["sort_order"],
                is_common_core=dim_def.get("is_common_core", True),
            )
            db.add(dim)
            db.flush()
            for item_def in dim_def["items"]:
                db.add(
                    Item(
                        dimension_id=dim.id,
                        item_code=item_def["item_code"],
                        stem=item_def["stem"],
                        sort_order=item_def["sort_order"],
                        reverse_scored=item_def.get("reverse_scored", False),
                    )
                )
    db.commit()


def init_and_seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_db(db)


if __name__ == "__main__":
    init_and_seed()
    print("DB initialized and scales seeded.")
