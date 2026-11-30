from __future__ import annotations

from datetime import date, datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.security import hash_password


def _default_seed_users() -> dict[str, dict[str, Any]]:
    demo_hash = hash_password("moolagi123")
    return {
        "karyawan": {
            "id": "usr-karyawan-01",
            "username": "karyawan",
            "full_name": "Karyawan Outlet Moolagi",
            "password_hash": demo_hash,
            "role": "karyawan",
            "is_active": True,
        },
        "cfo": {
            "id": "usr-cfo-01",
            "username": "cfo",
            "full_name": "CFO / Pembelian Moolagi",
            "password_hash": demo_hash,
            "role": "cfo",
            "is_active": True,
        },
        "owner": {
            "id": "usr-owner-01",
            "username": "owner",
            "full_name": "Pemilik Moolagi Susu",
            "password_hash": demo_hash,
            "role": "owner",
            "is_active": True,
        },
    }


def _default_seed_ingredients() -> dict[str, dict[str, Any]]:
    # Daftar bahan & satuan bulat berdasarkan hasil diskusi Kak Fahmi & Kak Dida (27 Nov 2026)
    items = [
        ("ING-ESKRIM", "Es Krim Vanila (1 ember = 8L)", "ember", 1, True, False),
        ("ING-SUSU", "Susu Pasteurisasi", "liter", 1, True, False),
        ("ING-POWDER", "Powder Minuman (All Varian)", "kg", 2, True, False),
        ("ING-CRUMBLE-CNC", "Crumble Cookies & Cream", "kg", 1, True, False),
        ("ING-CRUMBLE-MATCHA", "Crumble Matcha", "kg", 1, True, False),
        ("ING-CRUMBLE-RV", "Crumble Red Velvet", "kg", 1, False, False),
        ("ING-CRUMBLE-TIRA", "Crumble Tiramisu", "kg", 1, False, False),
        ("ING-ESBATU", "Es Batu (1 bal = 10kg)", "bal", 1, True, False),
        ("ING-SKM", "Susu Kental Manis (SKM)", "kaleng", 2, False, False),
        ("ING-CHEESE", "Cheese Foam", "pack", 3, False, False),
        ("ING-CUP-14", "Cup 14oz - Small (1 pack = 50 pcs)", "pack", 2, False, False),
        ("ING-CUP-22", "Cup 22oz - Large (1 pack = 50 pcs)", "pack", 2, False, False),
        ("ING-LID-DOME", "Lid Dome (Tutup Moo Float)", "pack", 2, False, False),
        ("ING-SEDOTAN-BIASA", "Sedotan Biasa", "pack", 2, False, False),
        ("ING-SEDOTAN-SENDOK", "Sedotan Sendok", "pack", 2, False, False),
        ("ING-PLASTIK", "Plastik T", "pack", 2, False, False),
        ("ING-SEALER", "Lid Sealer (0 = roll terakhir dipakai)", "roll", 3, False, False),
    ]
    return {
        code: {
            "id": code,
            "code": code,
            "name": name,
            "unit": unit,
            "lead_time_days": lead_time,
            "is_critical": critical,
            "is_assumption": assumption,
            "is_active": True,
        }
        for code, name, unit, lead_time, critical, assumption in items
    }


class MemoryStore:
    """Penyimpanan in-memory untuk pengembangan & pengujian lokal tanpa kredensial Supabase."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._users = _default_seed_users()
        self._ingredients = _default_seed_ingredients()
        self._rop_results: list[dict[str, Any]] = []
        self._daily_summaries: dict[date, dict[str, Any]] = {}
        base_ts = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)

        # Stok awal contoh (menampilkan campuran kondisi KRITIS, PERLU_PESAN, dan AMAN)
        seed_stocks = [
            ("ING-ESKRIM", 1.0),
            ("ING-SUSU", 35.0),
            ("ING-POWDER", 2.0),
            ("ING-CRUMBLE-CNC", 1.0),
            ("ING-CRUMBLE-MATCHA", 1.5),
            ("ING-CRUMBLE-RV", 3.0),
            ("ING-CRUMBLE-TIRA", 3.0),
            ("ING-ESBATU", 1.0),
            ("ING-SKM", 12.0),
            ("ING-CHEESE", 8.0),
            ("ING-CUP-14", 10.0),
            ("ING-CUP-22", 10.0),
            ("ING-LID-DOME", 12.0),
            ("ING-SEDOTAN-BIASA", 3.0),
            ("ING-SEDOTAN-SENDOK", 3.0),
            ("ING-PLASTIK", 6.0),
            ("ING-SEALER", 2.0),
        ]
        self._stock_logs: list[dict[str, Any]] = []
        for idx, (ing_id, qty) in enumerate(seed_stocks, start=1):
            ing = self._ingredients[ing_id]
            self._stock_logs.append(
                {
                    "id": f"log-seed-{idx:02d}",
                    "log_date": date(2026, 11, 27),
                    "ingredient_id": ing_id,
                    "ingredient_name": ing["name"],
                    "unit": ing["unit"],
                    "closing_stock": qty,
                    "restock_qty": 0.0,
                    "is_stockout_day": False,
                    "notes": "Seed data awal (satuan bulat Kak Dida)",
                    "recorded_by": "karyawan",
                    "created_at": base_ts,
                }
            )

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        user = self._users.get(username)
        if user and user.get("is_active", True):
            return user
        return None

    def _latest_log_map(self) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        sorted_logs = sorted(
            self._stock_logs,
            key=lambda x: (x["log_date"], x["created_at"]),
            reverse=True,
        )
        for log in sorted_logs:
            ing_id = log["ingredient_id"]
            if ing_id not in latest:
                latest[ing_id] = log
        return latest

    def list_ingredients(self) -> list[dict[str, Any]]:
        latest_map = self._latest_log_map()
        result: list[dict[str, Any]] = []
        for ing in self._ingredients.values():
            if not ing.get("is_active", True):
                continue
            latest = latest_map.get(ing["id"])
            result.append(
                {
                    "id": ing["id"],
                    "code": ing["code"],
                    "name": ing["name"],
                    "unit": ing["unit"],
                    "lead_time_days": ing["lead_time_days"],
                    "is_critical": ing["is_critical"],
                    "is_assumption": ing["is_assumption"],
                    "latest_closing_stock": latest["closing_stock"] if latest else None,
                    "latest_log_date": latest["log_date"] if latest else None,
                }
            )
        return result

    def create_stock_closing(
        self,
        log_date: date,
        items: list[dict[str, Any]],
        user: dict[str, Any],
    ) -> list[dict[str, Any]]:
        for item in items:
            if item["ingredient_id"] not in self._ingredients:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={
                        "code": "INGREDIENT_NOT_FOUND",
                        "message": f"Bahan baku '{item['ingredient_id']}' tidak ditemukan.",
                    },
                )

        now = datetime.now(timezone.utc)
        created: list[dict[str, Any]] = []
        for item in items:
            ing = self._ingredients[item["ingredient_id"]]
            record = {
                "id": f"log-{uuid4().hex[:12]}",
                "log_date": log_date,
                "ingredient_id": ing["id"],
                "ingredient_name": ing["name"],
                "unit": ing["unit"],
                "closing_stock": float(item["closing_stock"]),
                "restock_qty": float(item.get("restock_qty", 0.0)),
                "is_stockout_day": bool(item.get("is_stockout_day", False)),
                "notes": item.get("notes"),
                "recorded_by": user["username"],
                "created_at": now,
            }
            self._stock_logs.append(record)
            created.append(record)
        return created

    def list_stock_history(
        self,
        ingredient_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        rows = list(self._stock_logs)
        if ingredient_id:
            rows = [r for r in rows if r["ingredient_id"] == ingredient_id]
        if date_from:
            rows = [r for r in rows if r["log_date"] >= date_from]
        if date_to:
            rows = [r for r in rows if r["log_date"] <= date_to]
        rows.sort(key=lambda x: (x["log_date"], x["created_at"]), reverse=True)
        return rows[:limit]

    def list_latest_stocks(self) -> list[dict[str, Any]]:
        latest_map = self._latest_log_map()
        ordered: list[dict[str, Any]] = []
        for ing_id in self._ingredients:
            if ing_id in latest_map:
                ordered.append(latest_map[ing_id])
        return ordered

    def save_rop_results(self, calc_date: date, items: list[dict[str, Any]]) -> None:
        self._rop_results = [
            {**item, "calc_date": calc_date} for item in items
        ]

    def get_daily_summary(self, summary_date: date) -> dict[str, Any] | None:
        return self._daily_summaries.get(summary_date)

    def save_daily_summary(
        self,
        summary_date: date,
        summary_text: str,
        source: str,
        alert_count: int,
        fallback_reason: str | None = None,
    ) -> dict[str, Any]:
        record = {
            "id": f"sum-{uuid4().hex[:12]}",
            "summary_date": summary_date,
            "summary_text": summary_text,
            "source": source,
            "alert_count": alert_count,
            "fallback_reason": fallback_reason,
            "created_at": datetime.now(timezone.utc),
        }
        self._daily_summaries[summary_date] = record
        return record

    def list_daily_summaries(self, limit: int = 14) -> list[dict[str, Any]]:
        rows = sorted(
            self._daily_summaries.values(),
            key=lambda x: (x["summary_date"], x["created_at"]),
            reverse=True,
        )
        return rows[:limit]


class PostgresStore:
    """Penyimpanan PostgreSQL (Supabase) menggunakan psycopg v3."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def _connect(self):
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(
            self._database_url,
            row_factory=dict_row,
            prepare_threshold=None,
        )

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        query = """
            SELECT id, username, full_name, password_hash, role, is_active
            FROM users
            WHERE username = %s AND is_active = TRUE
            LIMIT 1
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, (username,))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_ingredients(self) -> list[dict[str, Any]]:
        query = """
            SELECT
                i.id,
                i.code,
                i.name,
                i.unit,
                i.lead_time_days,
                i.is_critical,
                i.is_assumption,
                sl.closing_stock AS latest_closing_stock,
                sl.log_date AS latest_log_date
            FROM ingredients i
            LEFT JOIN LATERAL (
                SELECT closing_stock, log_date
                FROM stock_logs
                WHERE ingredient_id = i.id
                ORDER BY log_date DESC, created_at DESC
                LIMIT 1
            ) sl ON TRUE
            WHERE i.is_active = TRUE
            ORDER BY i.is_critical DESC, i.name ASC
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            return [
                {
                    **dict(r),
                    "latest_closing_stock": (
                        float(r["latest_closing_stock"])
                        if r["latest_closing_stock"] is not None
                        else None
                    ),
                }
                for r in rows
            ]

    def create_stock_closing(
        self,
        log_date: date,
        items: list[dict[str, Any]],
        user: dict[str, Any],
    ) -> list[dict[str, Any]]:
        ing_ids = list({item["ingredient_id"] for item in items})
        with self._connect() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, unit FROM ingredients WHERE id = ANY(%s) AND is_active = TRUE",
                (ing_ids,),
            )
            found = {row["id"]: dict(row) for row in cur.fetchall()}
            for item in items:
                if item["ingredient_id"] not in found:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail={
                            "code": "INGREDIENT_NOT_FOUND",
                            "message": f"Bahan baku '{item['ingredient_id']}' tidak ditemukan.",
                        },
                    )

            created: list[dict[str, Any]] = []
            insert_sql = """
                INSERT INTO stock_logs (
                    log_date, ingredient_id, closing_stock, restock_qty,
                    is_stockout_day, notes, recorded_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id::text, log_date, ingredient_id, closing_stock,
                          restock_qty, is_stockout_day, notes, created_at
            """
            for item in items:
                cur.execute(
                    insert_sql,
                    (
                        log_date,
                        item["ingredient_id"],
                        item["closing_stock"],
                        item.get("restock_qty", 0.0),
                        item.get("is_stockout_day", False),
                        item.get("notes"),
                        user["id"],
                    ),
                )
                row = dict(cur.fetchone())
                ing = found[item["ingredient_id"]]
                created.append(
                    {
                        "id": row["id"],
                        "log_date": row["log_date"],
                        "ingredient_id": ing["id"],
                        "ingredient_name": ing["name"],
                        "unit": ing["unit"],
                        "closing_stock": float(row["closing_stock"]),
                        "restock_qty": float(row["restock_qty"]),
                        "is_stockout_day": row["is_stockout_day"],
                        "notes": row["notes"],
                        "recorded_by": user["username"],
                        "created_at": row["created_at"],
                    }
                )
            return created

    def list_stock_history(
        self,
        ingredient_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = ["TRUE"]
        params: list[Any] = []
        if ingredient_id:
            clauses.append("sl.ingredient_id = %s")
            params.append(ingredient_id)
        if date_from:
            clauses.append("sl.log_date >= %s")
            params.append(date_from)
        if date_to:
            clauses.append("sl.log_date <= %s")
            params.append(date_to)
        params.append(limit)

        query = f"""
            SELECT
                sl.id::text AS id,
                sl.log_date,
                sl.ingredient_id,
                i.name AS ingredient_name,
                i.unit,
                sl.closing_stock,
                sl.restock_qty,
                sl.is_stockout_day,
                sl.notes,
                u.username AS recorded_by,
                sl.created_at
            FROM stock_logs sl
            JOIN ingredients i ON i.id = sl.ingredient_id
            JOIN users u ON u.id = sl.recorded_by
            WHERE {' AND '.join(clauses)}
            ORDER BY sl.log_date DESC, sl.created_at DESC
            LIMIT %s
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            return [
                {
                    **dict(r),
                    "closing_stock": float(r["closing_stock"]),
                    "restock_qty": float(r["restock_qty"]),
                }
                for r in rows
            ]

    def list_latest_stocks(self) -> list[dict[str, Any]]:
        query = """
            SELECT DISTINCT ON (sl.ingredient_id)
                sl.id::text AS id,
                sl.log_date,
                sl.ingredient_id,
                i.name AS ingredient_name,
                i.unit,
                sl.closing_stock,
                sl.restock_qty,
                sl.is_stockout_day,
                sl.notes,
                u.username AS recorded_by,
                sl.created_at
            FROM stock_logs sl
            JOIN ingredients i ON i.id = sl.ingredient_id
            JOIN users u ON u.id = sl.recorded_by
            WHERE i.is_active = TRUE
            ORDER BY sl.ingredient_id, sl.log_date DESC, sl.created_at DESC
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            return [
                {
                    **dict(r),
                    "closing_stock": float(r["closing_stock"]),
                    "restock_qty": float(r["restock_qty"]),
                }
                for r in rows
            ]

    def save_rop_results(self, calc_date: date, items: list[dict[str, Any]]) -> None:
        upsert_sql = """
            INSERT INTO rop_results (
                calc_date, ingredient_id, predicted_daily_demand, safety_stock,
                reorder_point, closing_stock, needs_reorder, method_used, formula_explanation
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (calc_date, ingredient_id) DO UPDATE SET
                predicted_daily_demand = EXCLUDED.predicted_daily_demand,
                safety_stock = EXCLUDED.safety_stock,
                reorder_point = EXCLUDED.reorder_point,
                closing_stock = EXCLUDED.closing_stock,
                needs_reorder = EXCLUDED.needs_reorder,
                method_used = EXCLUDED.method_used,
                formula_explanation = EXCLUDED.formula_explanation,
                created_at = NOW()
        """
        with self._connect() as conn, conn.transaction(), conn.cursor() as cur:
            for item in items:
                cur.execute(
                    upsert_sql,
                    (
                        calc_date,
                        item["ingredient_id"],
                        item["avg_daily_demand"],
                        item["safety_stock"],
                        item["reorder_point"],
                        item["closing_stock"],
                        item["needs_reorder"],
                        item["method_used"],
                        item["formula_explanation"],
                    ),
                )

    def get_daily_summary(self, summary_date: date) -> dict[str, Any] | None:
        query = """
            SELECT id::text AS id, summary_date, summary_text, source, alert_count, created_at
            FROM daily_summaries
            WHERE summary_date = %s
            LIMIT 1
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, (summary_date,))
            row = cur.fetchone()
            return {**dict(row), "fallback_reason": None} if row else None

    def save_daily_summary(
        self,
        summary_date: date,
        summary_text: str,
        source: str,
        alert_count: int,
        fallback_reason: str | None = None,
    ) -> dict[str, Any]:
        upsert_sql = """
            INSERT INTO daily_summaries (summary_date, summary_text, source, alert_count)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (summary_date) DO UPDATE SET
                summary_text = EXCLUDED.summary_text,
                source = EXCLUDED.source,
                alert_count = EXCLUDED.alert_count,
                created_at = NOW()
            RETURNING id::text AS id, summary_date, summary_text, source, alert_count, created_at
        """
        with self._connect() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(upsert_sql, (summary_date, summary_text, source, alert_count))
            row = dict(cur.fetchone())
            return {**row, "fallback_reason": fallback_reason}

    def list_daily_summaries(self, limit: int = 14) -> list[dict[str, Any]]:
        query = """
            SELECT id::text AS id, summary_date, summary_text, source, alert_count, created_at
            FROM daily_summaries
            ORDER BY summary_date DESC, created_at DESC
            LIMIT %s
        """
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, (limit,))
            return [{**dict(r), "fallback_reason": None} for r in cur.fetchall()]


@lru_cache
def get_store() -> MemoryStore | PostgresStore:
    settings = get_settings()
    if settings.storage_mode == "postgres":
        return PostgresStore(settings.database_url)
    return MemoryStore()
