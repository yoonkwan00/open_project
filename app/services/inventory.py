import json
import os
import sqlite3
import math

from pathlib import Path
from datetime import date, timedelta
from contextlib import closing


# 프로젝트 최상위 경로
ROOT = Path(__file__).resolve().parents[2]


# 기존 B파트 재료 데이터 불러오기
CATALOG = {
    item["id"]: item
    for item in json.loads(
        (ROOT / "data/ingredients.json").read_text(
            encoding="utf-8"
        )
    )
}


# 재료별 기본 보관 일수 불러오기
DAYS = json.loads(
    (ROOT / "data/shelf_life.json").read_text(
        encoding="utf-8"
    )
)


# 두 JSON 파일의 재료 ID 일치 여부 확인
if set(CATALOG) != set(DAYS):
    raise ValueError("재료 ID와 보관 일수 데이터가 일치하지 않습니다.")


# SQLite 데이터베이스 연결
def connect():
    db_path = os.getenv(
        "FRIDGE_DB",
        str(ROOT / "data/fridge.sqlite3")
    )

    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row

    return db


# 데이터베이스 초기화
def init_db():
    with closing(connect()) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY,
                ingredient_id TEXT NOT NULL,
                quantity REAL NOT NULL CHECK(quantity > 0),
                purchased TEXT NOT NULL,
                expiry TEXT NOT NULL,
                manual INTEGER NOT NULL
            )
        """)


# 재료 등록
def register_ingredient(
    ingredient_id: str,
    quantity: float,
    purchased: date | None = None,
    expiry: date | None = None
):

    # 재료 ID 확인
    if ingredient_id not in CATALOG:
        raise ValueError("존재하지 않는 재료입니다.")

    # 수량 확인
    if not math.isfinite(quantity) or quantity <= 0:
        raise ValueError("수량은 0보다 커야 합니다.")

    # 구매일 기본값 설정
    purchased = purchased or date.today()

    # 날짜 유효성 검사
    if purchased > date.today():
        raise ValueError("구매일은 미래 날짜일 수 없습니다.")

    if expiry and expiry < purchased:
        raise ValueError("관리 기한은 구매일보다 빠를 수 없습니다.")

    # 관리 기한 자동 계산
    end = expiry or (
        purchased + timedelta(days=DAYS[ingredient_id])
    )

    # 직접 입력 여부
    manual = int(expiry is not None)

    # 데이터베이스 저장
    with closing(connect()) as db, db:
        cursor = db.execute("""
            INSERT INTO inventory (
                ingredient_id,
                quantity,
                purchased,
                expiry,
                manual
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            ingredient_id,
            quantity,
            purchased.isoformat(),
            end.isoformat(),
            manual
        ))

        return cursor.lastrowid


# 등록된 재료 목록 조회
def list_inventory():
    with closing(connect()) as db:
        rows = [
            dict(row)
            for row in db.execute("""
                SELECT *
                FROM inventory
                ORDER BY expiry, id
            """)
        ]

    # 재료 이름과 남은 일수 계산
    for row in rows:
        row["name"] = CATALOG[row["ingredient_id"]]["ko"]

        expiry_date = date.fromisoformat(row["expiry"])

        row["remaining"] = (
            expiry_date - date.today()
        ).days

    return rows


# 등록된 재료 삭제
def delete_ingredient(row_id: int):
    with closing(connect()) as db, db:
        cursor = db.execute("""
            DELETE FROM inventory
            WHERE id = ?
        """, (row_id,))

        return cursor.rowcount > 0

def update_ingredient(
    row_id: int,
    quantity: float | None = None,
    expiry: date | None = None
) -> bool:

    if quantity is None and expiry is None:
        raise ValueError("수정할 내용이 없습니다.")

    if quantity is not None:
        if not math.isfinite(quantity) or quantity <= 0:
            raise ValueError("수량은 0보다 커야 합니다.")

    with closing(connect()) as conn:

        with conn:

            row = conn.execute(
                """
                SELECT quantity, purchased, expiry, manual
                FROM inventory
                WHERE id = ?
                """,
                (row_id,)
            ).fetchone()

            if row is None:
                return False

            purchased = date.fromisoformat(
                row["purchased"]
            )

            new_quantity = (
                quantity
                if quantity is not None
                else row["quantity"]
            )

            new_expiry = (
                expiry
                if expiry is not None
                else date.fromisoformat(row["expiry"])
            )

            if new_expiry < purchased:
                raise ValueError(
                    "관리 기한은 구매일보다 빠를 수 없습니다."
                )

            manual = (
                1 if expiry is not None
                else row["manual"]
            )

            conn.execute(
                """
                UPDATE inventory
                SET quantity = ?,
                    expiry = ?,
                    manual = ?
                WHERE id = ?
                """,
                (
                    new_quantity,
                    new_expiry.isoformat(),
                    manual,
                    row_id
                )
            )

    return True