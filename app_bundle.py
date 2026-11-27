import asyncio
import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

import aiosqlite
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tobarka")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
DB_PATH = os.getenv("DB_PATH", "data/shop.db")

DEFAULT_STATUSES = [
    ("new", "Нова", 1, 0, 0),
    ("confirmed", "Підтверджена", 2, 0, 0),
    ("sent", "Відправлена", 3, 1, 0),
    ("done", "Успішно забрано", 4, 0, 1),
    ("returned", "Повернення / відмова", 5, 0, 0),
    ("canceled", "Скасована", 6, 0, 0),
]

DEFAULT_PRODUCTS = [
    ("ANC LX-10", 680.0, 100.0, 15),
    ("RKIFY Smart Pro", 1150.0, 150.0, 12),
    ("Mini Power 10000", 520.0, 80.0, 20),
]

DEFAULT_TEMPLATES = [
    ("confirm", "Вітаємо, {fio}! Підтверджуємо ваше замовлення ({product}) на суму {price} грн. Доставка: {city}, {branch}."),
    ("ttn", "{fio}, ваша посилка відправлена! ТТН: {ttn} ({city}, {branch})."),
    ("arrived", "{fio}, ваша посилка прибула до відділення {branch} у м. {city}. Будемо раді бачити вас!"),
    ("remind", "{fio}, нагадуємо про ваше замовлення у відділенні {branch} ({city}). Чекає на отримання!"),
    ("thanks", "Дякуємо за покупку, {fio}! Будемо вдячні за відгук та звертайтесь ще."),
]

DEFAULT_RULES = [
    ("Перший ривок тижня", "Виконати 5 успішних продажів за 7 днів", "done", 5, 7, 200.0, 1),
    ("Командний драйв", "Виконати 12 успішних продажів за 14 днів", "done", 12, 14, 500.0, 1),
]


def parse_admin_ids() -> list[int]:
    ids: list[int] = []
    for part in ADMIN_IDS_RAW.split(","):
        s = part.strip()
        if s.isdigit():
            ids.append(int(s))
    return ids


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def clean_phone(val: Any) -> str:
    s = clean_text(val)
    digits = re.sub(r"[^0-9+]", "", s)
    return digits or s


def clean_username(val: Any) -> str:
    s = clean_text(val)
    if not s:
        return ""
    s = re.sub(r"^https?://(t\.me|telegram\.me)/", "", s, flags=re.IGNORECASE)
    s = s.strip("/")
    if not s.startswith("@"):
        s = "@" + s
    return s


def parse_quick_lead_text(text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = " | ".join(lines)
    phone_m = re.search(r"(\+?380\d{9}|0\d{9})", joined.replace(" ", "").replace("-", ""))
    user_m = re.search(r"(@[A-Za-z0-9_]{3,})", joined)
    ttn_m = re.search(r"(20\d{12}|59\d{12}|0\d{9,13})", joined)
    price_m = re.search(r"(?:сума|ціна|грн|uah)?\s*[:\-]?\s*(\d+(?:[.,]\d{1,2})?)\s*(?:грн|uah)?", joined, re.IGNORECASE)

    fio = ""
    city = ""
    branch = ""
    note = ""

    for ln in lines:
        low = ln.lower()
        if low.startswith(("піб", "фіо", "клієнт")):
            fio = ln.split(":", 1)[-1].strip() if ":" in ln else ln
        elif low.startswith(("місто", "city")):
            city = ln.split(":", 1)[-1].strip() if ":" in ln else ln
        elif low.startswith(("відділення", "нп", "укрпошта", "branch")):
            branch = ln.split(":", 1)[-1].strip() if ":" in ln else ln
        elif low.startswith(("примітка", "коментар", "note")):
            note = ln.split(":", 1)[-1].strip() if ":" in ln else ln

    if not fio and lines:
        first = lines[0]
        if not first.startswith("@") and not re.fullmatch(r"[\+\d\s\-\(\)]+", first):
            fio = first

    price = 0.0
    if price_m:
        try:
            price = float(price_m.group(1).replace(",", "."))
        except ValueError:
            price = 0.0

    return {
        "fio": fio or "Клієнт",
        "phone": phone_m.group(1) if phone_m else "",
        "username": user_m.group(1) if user_m else "",
        "city": city,
        "branch": branch,
        "ttn": ttn_m.group(1) if ttn_m else "",
        "price": price,
        "note": note or text.strip(),
    }


class CoreDB:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.bot: Bot | None = None

    async def init(self) -> None:
        p = Path(self.db_path)
        if p.parent and str(p.parent) != ".":
            p.parent.mkdir(parents=True, exist_ok=True)

        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(
                """
                PRAGMA journal_mode = WAL;
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER UNIQUE NOT NULL,
                    username TEXT DEFAULT '',
                    full_name TEXT DEFAULT '',
                    role TEXT DEFAULT 'staff',
                    default_rate REAL DEFAULT 0,
                    active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS statuses (
                    code TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    sort_order INTEGER DEFAULT 0,
                    requires_ttn INTEGER DEFAULT 0,
                    is_done INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    price REAL DEFAULT 0,
                    payout REAL DEFAULT 0,
                    stock INTEGER DEFAULT 0,
                    active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS staff_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    rate REAL NOT NULL,
                    UNIQUE(tg_id, product_id)
                );

                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    staff_tg_id INTEGER NOT NULL,
                    fio TEXT NOT NULL,
                    phone TEXT DEFAULT '',
                    username TEXT DEFAULT '',
                    city TEXT DEFAULT '',
                    branch TEXT DEFAULT '',
                    product_id INTEGER,
                    product_name TEXT DEFAULT '',
                    color TEXT DEFAULT '',
                    price REAL DEFAULT 0,
                    payout REAL DEFAULT 0,
                    ttn TEXT DEFAULT '',
                    status TEXT DEFAULT 'new',
                    note TEXT DEFAULT '',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    staff_tg_id INTEGER NOT NULL,
                    client_id INTEGER,
                    amount REAL NOT NULL,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    comment TEXT DEFAULT '',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS templates (
                    code TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    text TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS bonus_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    condition_text TEXT DEFAULT '',
                    target_status TEXT DEFAULT 'done',
                    target_count INTEGER DEFAULT 5,
                    days_window INTEGER DEFAULT 7,
                    bonus_amount REAL DEFAULT 0,
                    active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS bonus_awards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id INTEGER NOT NULL,
                    staff_tg_id INTEGER NOT NULL,
                    period_key TEXT NOT NULL,
                    amount REAL NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(rule_id, staff_tg_id, period_key)
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS action_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_tg_id INTEGER,
                    action TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

            for code, title, order_idx, req_ttn, is_done in DEFAULT_STATUSES:
                await db.execute(
                    """
                    INSERT OR IGNORE INTO statuses (code, title, sort_order, requires_ttn, is_done)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (code, title, order_idx, req_ttn, is_done),
                )

            cur = await db.execute("SELECT COUNT(*) FROM products")
            cnt_p = (await cur.fetchone())[0]
            if cnt_p == 0:
                for name, price, payout, stock in DEFAULT_PRODUCTS:
                    await db.execute(
                        "INSERT INTO products (name, price, payout, stock, active) VALUES (?, ?, ?, ?, 1)",
                        (name, price, payout, stock),
                    )

            for code, text in DEFAULT_TEMPLATES:
                await db.execute(
                    "INSERT OR IGNORE INTO templates (code, title, text) VALUES (?, ?, ?)",
                    (code, code, text),
                )

            cur = await db.execute("SELECT COUNT(*) FROM bonus_rules")
            cnt_r = (await cur.fetchone())[0]
            if cnt_r == 0:
                for title, cond, st, cnt, days, amt, act in DEFAULT_RULES:
                    await db.execute(
                        """
                        INSERT INTO bonus_rules (title, condition_text, target_status, target_count, days_window, bonus_amount, active)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (title, cond, st, cnt, days, amt, act),
                    )

            defaults_settings = {
                "report_time": "21:00",
                "last_report": "",
                "auto_backup": "0",
                "default_payout": "100",
            }
            for k, v in defaults_settings.items():
                await db.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, v),
                )

            for admin_id in parse_admin_ids():
                await db.execute(
                    """
                    INSERT INTO users (tg_id, username, full_name, role, active)
                    VALUES (?, '', 'Admin', 'admin', 1)
                    ON CONFLICT(tg_id) DO UPDATE SET role='admin', active=1
                    """,
                    (admin_id,),
                )

            await db.commit()

    async def q(self, sql: str, params: tuple[Any, ...] = (), fetch: str = "all") -> Any:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(sql, params)
            if fetch == "one":
                row = await cur.fetchone()
                await db.commit()
                return dict(row) if row else None
            if fetch == "val":
                row = await cur.fetchone()
                await db.commit()
                return row[0] if row else None
            if fetch == "none":
                await db.commit()
                return cur.lastrowid
            rows = await cur.fetchall()
            await db.commit()
            return [dict(r) for r in rows]

    async def log(self, actor_tg_id: int | None, action: str, details: str = "") -> None:
        await self.q(
            "INSERT INTO action_logs (actor_tg_id, action, details) VALUES (?, ?, ?)",
            (actor_tg_id, action, details),
            fetch="none",
        )

    async def setting(self, key: str, value: str | None = None) -> str:
        if value is not None:
            await self.q(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
                """,
                (key, str(value)),
                fetch="none",
            )
            return str(value)
        val = await self.q("SELECT value FROM settings WHERE key = ?", (key,), fetch="val")
        return str(val) if val is not None else ""

    async def ensure_user(self, tg_id: int, username: str = "", full_name: str = "") -> dict[str, Any]:
        is_admin = tg_id in parse_admin_ids()
        existing = await self.q("SELECT * FROM users WHERE tg_id = ?", (tg_id,), fetch="one")
        if not existing:
            role = "admin" if is_admin else "staff"
            await self.q(
                """
                INSERT INTO users (tg_id, username, full_name, role, active)
                VALUES (?, ?, ?, ?, 1)
                """,
                (tg_id, clean_text(username).lstrip("@"), clean_text(full_name) or f"User {tg_id}", role),
                fetch="none",
            )
        else:
            new_role = "admin" if is_admin else existing["role"]
            await self.q(
                """
                UPDATE users
                SET username = CASE WHEN ? != '' THEN ? ELSE username END,
                    full_name = CASE WHEN ? != '' THEN ? ELSE full_name END,
                    role = ?
                WHERE tg_id = ?
                """,
                (
                    clean_text(username).lstrip("@"),
                    clean_text(username).lstrip("@"),
                    clean_text(full_name),
                    clean_text(full_name),
                    new_role,
                    tg_id,
                ),
                fetch="none",
            )
        return await self.q("SELECT * FROM users WHERE tg_id = ?", (tg_id,), fetch="one")

    async def is_admin(self, tg_id: int) -> bool:
        if tg_id in parse_admin_ids():
            return True
        u = await self.q("SELECT role, active FROM users WHERE tg_id = ?", (tg_id,), fetch="one")
        return bool(u and u.get("active") and u.get("role") == "admin")

    async def admins(self) -> list[dict[str, Any]]:
        rows = await self.q("SELECT * FROM users WHERE role = 'admin' AND active = 1", fetch="all")
        known_ids = {r["tg_id"] for r in rows}
        for aid in parse_admin_ids():
            if aid not in known_ids:
                rows.append({"tg_id": aid, "username": "", "full_name": f"Admin {aid}", "role": "admin", "active": 1})
        return rows

    async def notify_admins(self, text: str) -> None:
        if not self.bot:
            return
        for adm in await self.admins():
            try:
                await self.bot.send_message(adm["tg_id"], text)
            except Exception:
                logger.exception("Failed to notify admin %s", adm.get("tg_id"))

    async def calc_payout(self, staff_tg_id: int, product_id: int | None) -> float:
        if product_id:
            sr = await self.q(
                "SELECT rate FROM staff_rates WHERE tg_id = ? AND product_id = ?",
                (staff_tg_id, product_id),
                fetch="one",
            )
            if sr:
                return float(sr["rate"])
            prod = await self.q("SELECT payout FROM products WHERE id = ?", (product_id,), fetch="one")
            if prod and prod.get("payout") is not None:
                return float(prod["payout"])

        user = await self.q("SELECT default_rate FROM users WHERE tg_id = ?", (staff_tg_id,), fetch="one")
        if user and float(user.get("default_rate") or 0) > 0:
            return float(user["default_rate"])

        def_pay = await self.setting("default_payout")
        try:
            return float(def_pay or 100.0)
        except ValueError:
            return 100.0

    async def sync_client_ledger(self, client_row: dict[str, Any]) -> None:
        cid = int(client_row["id"])
        staff_id = int(client_row["staff_tg_id"])
        payout = float(client_row.get("payout") or 0)
        status = clean_text(client_row.get("status"))

        await self.q("DELETE FROM ledger WHERE client_id = ? AND kind = 'sale'", (cid,), fetch="none")

        if payout <= 0:
            return

        if status == "done":
            await self.q(
                """
                INSERT INTO ledger (staff_tg_id, client_id, amount, kind, status, comment)
                VALUES (?, ?, ?, 'sale', 'due', ?)
                """,
                (staff_id, cid, payout, f"Виплата за замовлення #{cid} ({client_row.get('fio', '')})"),
                fetch="none",
            )
        elif status in ("new", "confirmed", "sent"):
            await self.q(
                """
                INSERT INTO ledger (staff_tg_id, client_id, amount, kind, status, comment)
                VALUES (?, ?, ?, 'sale', 'pending', ?)
                """,
                (staff_id, cid, payout, f"Очікується за замовленням #{cid}"),
                fetch="none",
            )

    async def create_client(self, staff_tg_id: int, data: dict[str, Any]) -> dict[str, Any]:
        fio = clean_text(data.get("fio")) or "Без ПІБ"
        phone = clean_phone(data.get("phone"))
        username = clean_username(data.get("username"))
        city = clean_text(data.get("city"))
        branch = clean_text(data.get("branch"))
        color = clean_text(data.get("color"))
        ttn = clean_text(data.get("ttn"))
        status = clean_text(data.get("status")) or "new"
        note = clean_text(data.get("note"))

        product_id = data.get("product_id")
        product_id = int(product_id) if product_id not in (None, "", "null") else None

        prod = None
        if product_id:
            prod = await self.q("SELECT * FROM products WHERE id = ?", (product_id,), fetch="one")

        product_name = clean_text(data.get("product_name")) or (prod["name"] if prod else "")
        raw_price = data.get("price")
        if raw_price in (None, "", "null"):
            price = float(prod["price"]) if prod else 0.0
        else:
            price = float(raw_price)

        payout = float(data["payout"]) if data.get("payout") not in (None, "", "null") else await self.calc_payout(staff_tg_id, product_id)

        client_id = await self.q(
            """
            INSERT INTO clients (
                staff_tg_id, fio, phone, username, city, branch,
                product_id, product_name, color, price, payout, ttn, status, note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                staff_tg_id, fio, phone, username, city, branch,
                product_id, product_name, color, price, payout, ttn, status, note,
            ),
            fetch="none",
        )

        if prod and status != "canceled":
            await self.q(
                "UPDATE products SET stock = CASE WHEN stock > 0 THEN stock - 1 ELSE 0 END WHERE id = ?",
                (product_id,),
                fetch="none",
            )

        row = await self.q("SELECT * FROM clients WHERE id = ?", (client_id,), fetch="one")
        await self.sync_client_ledger(row)
        await self.log(staff_tg_id, "create_client", f"#{client_id} {fio} ({price} грн)")
        return row

    async def set_client_status(self, client_id: int, new_status: str, ttn: str | None = None, actor_tg_id: int | None = None) -> dict[str, Any]:
        row = await self.q("SELECT * FROM clients WHERE id = ?", (client_id,), fetch="one")
        if not row:
            raise ValueError("Клієнта не знайдено")

        st_row = await self.q("SELECT * FROM statuses WHERE code = ?", (new_status,), fetch="one")
        if not st_row:
            raise ValueError("Невідомий статус")

        final_ttn = clean_text(ttn) if ttn is not None else clean_text(row.get("ttn"))
        if st_row.get("requires_ttn") and not final_ttn:
            raise ValueError("Для цього статусу обов'язково вкажіть ТТН")

        await self.q(
            """
            UPDATE clients
            SET status = ?, ttn = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, final_ttn, client_id),
            fetch="none",
        )

        updated = await self.q("SELECT * FROM clients WHERE id = ?", (client_id,), fetch="one")
        await self.sync_client_ledger(updated)
        await self.log(actor_tg_id, "set_status", f"#{client_id} -> {new_status}")
        return updated

    async def balance_summary(self, staff_tg_id: int) -> dict[str, float]:
        rows = await self.q(
            "SELECT status, COALESCE(SUM(amount), 0) AS total FROM ledger WHERE staff_tg_id = ? GROUP BY status",
            (staff_tg_id,),
            fetch="all",
        )
        by_st = {r["status"]: float(r["total"]) for r in rows}
        due = by_st.get("due", 0.0)
        pending = by_st.get("pending", 0.0)
        paid = by_st.get("paid", 0.0)
        done = due + paid
        return {"due": due, "pending": pending, "done": done, "paid": paid}

    async def cabinet_data(self, staff_tg_id: int) -> dict[str, Any]:
        bal = await self.balance_summary(staff_tg_id)
        total = await self.q("SELECT COUNT(*) FROM clients WHERE staff_tg_id = ?", (staff_tg_id,), fetch="val") or 0
        success = await self.q(
            "SELECT COUNT(*) FROM clients WHERE staff_tg_id = ? AND status = 'done'",
            (staff_tg_id,),
            fetch="val",
        ) or 0
        active = await self.q(
            "SELECT COUNT(*) FROM clients WHERE staff_tg_id = ? AND status NOT IN ('done', 'returned', 'canceled')",
            (staff_tg_id,),
            fetch="val",
        ) or 0

        lb = await self.q(
            """
            SELECT staff_tg_id, COUNT(*) AS cnt
            FROM clients
            WHERE status = 'done'
            GROUP BY staff_tg_id
            ORDER BY cnt DESC
            """,
            fetch="all",
        )
        team_cnt = await self.q("SELECT COUNT(*) FROM users WHERE active = 1", fetch="val") or 1
        rank = None
        for idx, item in enumerate(lb, start=1):
            if int(item["staff_tg_id"]) == int(staff_tg_id):
                rank = idx
                break

        return {
            "balance": bal,
            "total": int(total),
            "active": int(active),
            "success": int(success),
            "rank": rank,
            "team": int(team_cnt),
        }

    async def stats(self, days: int | None = None) -> dict[str, Any]:
        where = ""
        params: tuple[Any, ...] = ()
        if days and days > 0:
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            where = " WHERE created_at >= ?"
            params = (since,)

        clients_cnt = await self.q(f"SELECT COUNT(*) FROM clients{where}", params, fetch="val") or 0
        sales_cnt = await self.q(
            f"SELECT COUNT(*) FROM clients{where + (' AND' if where else ' WHERE')} status = 'done'",
            params,
            fetch="val",
        ) or 0
        revenue = await self.q(
            f"SELECT COALESCE(SUM(price), 0) FROM clients{where + (' AND' if where else ' WHERE')} status = 'done'",
            params,
            fetch="val",
        ) or 0.0
        payouts = await self.q(
            f"SELECT COALESCE(SUM(payout), 0) FROM clients{where + (' AND' if where else ' WHERE')} status = 'done'",
            params,
            fetch="val",
        ) or 0.0

        revenue_f = float(revenue)
        payouts_f = float(payouts)
        profit = revenue_f - payouts_f
        conv = round((int(sales_cnt) / int(clients_cnt) * 100.0), 1) if clients_cnt else 0.0

        return {
            "clients": int(clients_cnt),
            "sales": int(sales_cnt),
            "revenue": revenue_f,
            "payouts": payouts_f,
            "profit": profit,
            "conv": conv,
        }

    def stats_text(self, s: dict[str, Any], title: str = "Статистика") -> str:
        return (
            f"📊 {title}
"
            f"• Клієнтів: {s.get('clients', 0)}
"
            f"• Успішних продажів: {s.get('sales', 0)}
"
            f"• Конверсія: {s.get('conv', 0)}%
"
            f"• Оборот: {float(s.get('revenue', 0)):.2f} грн
"
            f"• Виплати: {float(s.get('payouts', 0)):.2f} грн
"
            f"• Прибуток: {float(s.get('profit', 0)):.2f} грн"
        )

    def backup(self) -> str:
        bdir = Path(self.db_path).parent / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = bdir / f"shop_{stamp}.db"
        if Path(self.db_path).exists():
            src = sqlite3.connect(self.db_path)
            dst = sqlite3.connect(str(dest))
            with dst:
                src.backup(dst)
            dst.close()
            src.close()
        return str(dest)


core = CoreDB(DB_PATH)


def verify_init_data(init_data: str) -> dict[str, Any] | None:
    if not init_data:
        return None
    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", "")
        if not received_hash or not BOT_TOKEN:
            return None

        data_check_string = "
".join(f"{k}={parsed[k]}" for k in sorted(parsed.keys()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
        computed_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(computed_hash, received_hash):
            return None

        user_raw = parsed.get("user", "")
        if user_raw:
            return json.loads(user_raw)
        return {"id": 0, "first_name": "MiniApp"}
    except Exception:
        return None


async def resolve_api_user(x_init_data: str | None) -> dict[str, Any]:
    tg_user = verify_init_data(x_init_data or "")
    if tg_user and tg_user.get("id"):
        full_name = " ".join(filter(None, [tg_user.get("first_name"), tg_user.get("last_name")]))
        return await core.ensure_user(
            int(tg_user["id"]),
            username=tg_user.get("username", ""),
            full_name=full_name,
        )

    admins = await core.admins()
    if admins:
        aid = int(admins[0]["tg_id"])
        return await core.ensure_user(aid, full_name="Admin")

    return {"tg_id": 0, "username": "", "full_name": "Guest", "role": "staff", "active": 1}


async def evaluate_bonus_rules() -> int:
    rules = await core.q("SELECT * FROM bonus_rules WHERE active = 1", fetch="all")
    staff_rows = await core.q("SELECT tg_id FROM users WHERE active = 1", fetch="all")
    awarded_cnt = 0
    now = datetime.now()
    period_key = now.strftime("%Y-W%W")

    for r in rules:
        days = int(r.get("days_window") or 7)
        since = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        target_cnt = int(r.get("target_count") or 1)
        bonus_amt = float(r.get("bonus_amount") or 0)
        rule_id = int(r["id"])

        for st in staff_rows:
            uid = int(st["tg_id"])
            cnt = await core.q(
                "SELECT COUNT(*) FROM clients WHERE staff_tg_id = ? AND status = ? AND created_at >= ?",
                (uid, r.get("target_status") or "done", since),
                fetch="val",
            ) or 0
            if int(cnt) >= target_cnt and bonus_amt > 0:
                exists = await core.q(
                    "SELECT id FROM bonus_awards WHERE rule_id = ? AND staff_tg_id = ? AND period_key = ?",
                    (rule_id, uid, period_key),
                    fetch="one",
                )
                if not exists:
                    await core.q(
                        "INSERT INTO bonus_awards (rule_id, staff_tg_id, period_key, amount) VALUES (?, ?, ?, ?)",
                        (rule_id, uid, period_key, bonus_amt),
                        fetch="none",
                    )
                    await core.q(
                        """
                        INSERT INTO ledger (staff_tg_id, client_id, amount, kind, status, comment)
                        VALUES (?, NULL, ?, 'bonus', 'due', ?)
                        """,
                        (uid, bonus_amt, f"Бонус за правило: {r['title']} ({period_key})"),
                        fetch="none",
                    )
                    awarded_cnt += 1
    return awarded_cnt


async def run_reminders() -> dict[str, int]:
    sent_stuck = 0
    sent_parcel = 0
    rows = await core.q(
        """
        SELECT * FROM clients
        WHERE status IN ('new', 'confirmed', 'sent')
          AND datetime(updated_at) <= datetime('now', '-2 days')
        """,
        fetch="all",
    )
    for c in rows:
        uid = int(c["staff_tg_id"])
        msg = (
            f"⏰ Нагадування по заявці #{c['id']} ({c.get('fio', '')})
"
            f"Статус: {c.get('status')} • Місто: {c.get('city', '-')}
"
            f"ТТН: {c.get('ttn') or 'немає'}"
        )
        if core.bot:
            try:
                await core.bot.send_message(uid, msg)
                if c.get("status") == "sent":
                    sent_parcel += 1
                else:
                    sent_stuck += 1
            except Exception:
                logger.exception("Failed to send reminder to %s", uid)
    return {"stuck": sent_stuck, "parcel": sent_parcel}


async def build_xlsx_bytes(days: int | None = None) -> bytes:
    wb = Workbook()
    ws_clients = wb.active
    ws_clients.title = "Clients"
    ws_clients.append(["ID", "Staff TG ID", "FIO", "Phone", "Username", "City", "Branch", "Product", "Price", "Payout", "TTN", "Status", "Created"])

    if days and days > 0:
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        clients = await core.q("SELECT * FROM clients WHERE created_at >= ? ORDER BY id DESC", (since,), fetch="all")
    else:
        clients = await core.q("SELECT * FROM clients ORDER BY id DESC", fetch="all")

    for c in clients:
        ws_clients.append([
            c["id"], c["staff_tg_id"], c["fio"], c["phone"], c["username"],
            c["city"], c["branch"], c["product_name"], float(c["price"] or 0),
            float(c["payout"] or 0), c["ttn"], c["status"], c["created_at"],
        ])

    ws_stats = wb.create_sheet("Summary")
    s = await core.stats(days)
    ws_stats.append(["Metric", "Value"])
    ws_stats.append(["Clients", s["clients"]])
    ws_stats.append(["Sales", s["sales"]])
    ws_stats.append(["Conversion (%)", s["conv"]])
    ws_stats.append(["Revenue", s["revenue"]])
    ws_stats.append(["Payouts", s["payouts"]])
    ws_stats.append(["Profit", s["profit"]])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def build_csv_bytes() -> bytes:
    clients = await core.q("SELECT * FROM clients ORDER BY id DESC", fetch="all")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "staff_tg_id", "fio", "phone", "username", "city", "branch", "product_name", "price", "payout", "ttn", "status", "created_at"])
    for c in clients:
        writer.writerow([
            c["id"], c["staff_tg_id"], c["fio"], c["phone"], c["username"],
            c["city"], c["branch"], c["product_name"], c["price"], c["payout"],
            c["ttn"], c["status"], c["created_at"],
        ])
    return out.getvalue().encode("utf-8-sig")


# --- TELEGRAM BOT ---
router = Router()
admin_router = Router()


def main_kb(is_adm: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="➕ Нова заявка"), KeyboardButton(text="📋 Мої заявки")],
        [KeyboardButton(text="💰 Баланс і кабінет"), KeyboardButton(text="📦 Каталог")],
    ]
    if WEBAPP_URL and WEBAPP_URL.startswith("https://"):
        rows.append([KeyboardButton(text="🚀 Відкрити Mini App", web_app=WebAppInfo(url=WEBAPP_URL))])
    if is_adm:
        rows.append([KeyboardButton(text="📊 Статистика"), KeyboardButton(text="⚙️ Адмін-панель")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    u = await core.ensure_user(
        message.from_user.id,
        username=message.from_user.username or "",
        full_name=message.from_user.full_name or "",
    )
    adm = await core.is_admin(message.from_user.id)
    await message.answer(
        f"Вітаємо, {u.get('full_name') or 'коллего'}! RKIFY SHOP готовий до роботи.
"
        "Можна швидко надіслати заявку текстом або скористатися кнопками нижче.",
        reply_markup=main_kb(adm),
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Команди:
"
        "/start — головне меню
"
        "/find <запит> — пошук заявки
"
        "/stats [днів] — статистика (адмін)
"
        "/xlsx [днів] — вигрузка Excel (адмін)
"
        "/export — вигрузка CSV (адмін)
"
        "/backup — резервна копія БД (адмін)"
    )


@router.message(F.text == "📦 Каталог")
@router.message(Command("catalog"))
async def cmd_catalog(message: Message) -> None:
    prods = await core.q("SELECT * FROM products WHERE active = 1 ORDER BY id DESC", fetch="all")
    if not prods:
        await message.answer("Каталог поки порожній.")
        return
    lines = ["📦 Каталог товарів:"]
    for p in prods:
        lines.append(f"• #{p['id']} {p['name']} — {p['price']} грн (виплата: {p['payout']} грн, залишок: {p['stock']})")
    await message.answer("
".join(lines))


@router.message(F.text == "💰 Баланс і кабінет")
@router.message(Command("balance"))
async def cmd_balance(message: Message) -> None:
    cab = await core.cabinet_data(message.from_user.id)
    bal = cab["balance"]
    await message.answer(
        f"💰 Ваш баланс:
"
        f"• До виплати: {bal['due']:.2f} грн
"
        f"• Очікують: {bal['pending']:.2f} грн
"
        f"• Зароблено всього: {bal['done']:.2f} грн
"
        f"• Виплачено: {bal['paid']:.2f} грн
"
        f"• Заявок: {cab['total']} (активних: {cab['active']}, успішних: {cab['success']})
"
        f"• Рейтинг: {f'#{cab["rank"]} з {cab["team"]}' if cab['rank'] else 'поза топом'}"
    )


@router.message(F.text == "📋 Мої заявки")
@router.message(Command("leads"))
async def cmd_leads(message: Message) -> None:
    adm = await core.is_admin(message.from_user.id)
    if adm:
        rows = await core.q("SELECT * FROM clients ORDER BY id DESC LIMIT 10", fetch="all")
    else:
        rows = await core.q("SELECT * FROM clients WHERE staff_tg_id = ? ORDER BY id DESC LIMIT 10", (message.from_user.id,), fetch="all")

    if not rows:
        await message.answer("Заявок поки немає.")
        return

    for c in rows:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Забрано", callback_data=f"st:{c['id']}:done"),
                    InlineKeyboardButton(text="🚚 Відправлено", callback_data=f"st:{c['id']}:sent"),
                    InlineKeyboardButton(text="↩️ Повернення", callback_data=f"st:{c['id']}:returned"),
                ]
            ]
        )
        await message.answer(
            f"#{c['id']} • {c['fio']} [{c['status']}]
"
            f"Тел: {c['phone'] or '-'} | Місто: {c['city'] or '-'} | Сума: {c['price']} грн
"
            f"ТТН: {c['ttn'] or '-'}",
            reply_markup=kb,
        )


@router.callback_query(F.data.startswith("st:"))
async def cb_status(callback: CallbackQuery) -> None:
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("Некоректні дані", show_alert=True)
        return
    _, cid_raw, new_st = parts
    try:
        updated = await core.set_client_status(int(cid_raw), new_st, actor_tg_id=callback.from_user.id)
        await callback.message.edit_text(
            f"#{updated['id']} • {updated['fio']} [{updated['status']}]
"
            f"Тел: {updated['phone'] or '-'} | Місто: {updated['city'] or '-'} | Сума: {updated['price']} грн
"
            f"ТТН: {updated['ttn'] or '-'}"
        )
        await callback.answer("Статус оновлено")
    except Exception as exc:
        await callback.answer(str(exc), show_alert=True)


@router.message(Command("find"))
async def cmd_find(message: Message) -> None:
    parts = (message.text or "").split(maxsplit=1)
    q = parts[1].strip() if len(parts) > 1 else ""
    if not q:
        await message.answer("Вкажіть пошуковий запит: /find ПІБ або телефон або ТТН")
        return
    like = f"%{q}%"
    rows = await core.q(
        """
        SELECT * FROM clients
        WHERE fio LIKE ? OR phone LIKE ? OR username LIKE ? OR ttn LIKE ? OR CAST(id AS TEXT) = ?
        ORDER BY id DESC LIMIT 10
        """,
        (like, like, like, like, q),
        fetch="all",
    )
    if not rows:
        await message.answer("Нічого не знайдено.")
        return
    out = [f"#{r['id']} • {r['fio']} [{r['status']}] — {r['price']} грн (ТТН: {r['ttn'] or '-'})" for r in rows]
    await message.answer("
".join(out))


@admin_router.message(F.text == "📊 Статистика")
@admin_router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        await message.answer("Доступно лише адміністраторам.")
        return
    parts = (message.text or "").split()
    days = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    s = await core.stats(days)
    await message.answer(core.stats_text(s, f"Статистика за {days} дн." if days else "Загальна статистика"))


@admin_router.message(F.text == "⚙️ Адмін-панель")
async def cmd_admin_panel(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        await message.answer("Доступно лише адміністраторам.")
        return
    await message.answer(
        "⚙️ Адмін-команди:
"
        "/stats [днів] — статистика
"
        "/xlsx [днів] — Excel звіт
"
        "/export — CSV вигрузка
"
        "/backup — бекап бази
"
        "/add_product Назва|Ціна|Виплата|Залишок
"
        "/pay @username або tg_id"
    )


@admin_router.message(Command("add_product"))
async def cmd_add_product(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        return
    raw = (message.text or "").split(maxsplit=1)
    if len(raw) < 2 or "|" not in raw[1]:
        await message.answer("Формат: /add_product Назва|Ціна|Виплата|Залишок")
        return
    cols = [c.strip() for c in raw[1].split("|")]
    name = cols[0]
    price = float(cols[1]) if len(cols) > 1 and cols[1] else 0.0
    payout = float(cols[2]) if len(cols) > 2 and cols[2] else 100.0
    stock = int(cols[3]) if len(cols) > 3 and cols[3].isdigit() else 10
    pid = await core.q(
        "INSERT INTO products (name, price, payout, stock, active) VALUES (?, ?, ?, ?, 1)",
        (name, price, payout, stock),
        fetch="none",
    )
    await message.answer(f"Товар #{pid} «{name}» додано.")


@admin_router.message(Command("pay"))
async def cmd_pay(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Вкажіть @username або tg_id: /pay @user")
        return
    target = parts[1].strip().lstrip("@")
    user = await core.q(
        "SELECT * FROM users WHERE username = ? OR CAST(tg_id AS TEXT) = ?",
        (target, target),
        fetch="one",
    )
    if not user:
        await message.answer("Співробітника не знайдено.")
        return
    uid = int(user["tg_id"])
    bal = await core.balance_summary(uid)
    if bal["due"] <= 0:
        await message.answer("Немає суми до виплати.")
        return
    await core.q(
        "UPDATE ledger SET status = 'paid' WHERE staff_tg_id = ? AND status = 'due'",
        (uid,),
        fetch="none",
    )
    await message.answer(f"Виплачено {bal['due']:.2f} грн співробітнику {user.get('full_name') or uid}.")


@admin_router.message(Command("xlsx"))
async def cmd_xlsx(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    days = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    content = await build_xlsx_bytes(days)
    doc = BufferedInputFile(content, filename="report.xlsx")
    await message.answer_document(doc, caption="Excel звіт")


@admin_router.message(Command("export"))
async def cmd_export(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        return
    content = await build_csv_bytes()
    doc = BufferedInputFile(content, filename="clients.csv")
    await message.answer_document(doc, caption="CSV вигрузка")


@admin_router.message(Command("backup"))
async def cmd_backup(message: Message) -> None:
    if not await core.is_admin(message.from_user.id):
        return
    path = core.backup()
    if os.path.exists(path):
        await message.answer_document(FSInputFile(path), caption="Резервна копія бази")
    else:
        await message.answer("Файл бази ще не створено.")


@router.message(F.text == "➕ Нова заявка")
async def cmd_new_lead_hint(message: Message) -> None:
    await message.answer(
        "Надішліть заявку одним повідомленням (наприклад):
"
        "Іван Петренко
+380991234567
@ivan_p
Київ, відділення 12
Сума: 850 грн"
    )


@router.message(F.text & ~F.text.startswith("/"))
async def fallback_lead_text(message: Message) -> None:
    txt = (message.text or "").strip()
    if len(txt) < 4:
        return
    parsed = parse_quick_lead_text(txt)
    created = await core.create_client(message.from_user.id, parsed)
    await message.answer(
        f"✅ Заявку #{created['id']} створено!
"
        f"• Клієнт: {created['fio']}
"
        f"• Контакт: {created['phone'] or created['username'] or '-'}
"
        f"• Сума: {created['price']} грн"
    )


# --- FASTAPI & WEBAPP ---
BASE_DIR = Path(__file__).resolve().parent
WEBAPP_DIR = BASE_DIR / "webapp"


async def hourly_jobs() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            await evaluate_bonus_rules()
            await run_reminders()
        except Exception:
            logger.exception("hourly_jobs error")


async def scheduler_jobs() -> None:
    while True:
        await asyncio.sleep(30)
        try:
            now = datetime.now()
            t = now.strftime("%H:%M")
            today = now.strftime("%Y-%m-%d")
            rep_time = await core.setting("report_time")
            last_rep = await core.setting("last_report")
            if rep_time and t == rep_time and today != last_rep:
                await core.setting("last_report", today)
                s = await core.stats(1)
                await core.notify_admins(core.stats_text(s, "Звіт за добу"))
                if now.weekday() == 6:
                    ws = await core.stats(7)
                    await core.notify_admins(core.stats_text(ws, "Тижневий звіт"))
                if await core.setting("auto_backup") == "1":
                    bpath = core.backup()
                    if os.path.exists(bpath) and core.bot:
                        for adm in await core.admins():
                            try:
                                await core.bot.send_document(adm["tg_id"], FSInputFile(bpath), caption="Автобекап БД")
                            except Exception:
                                pass
        except Exception:
            logger.exception("scheduler_jobs error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await core.init()
    bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
    core.bot = bot
    dp = Dispatcher()
    dp.include_router(admin_router)
    dp.include_router(router)

    tasks: list[asyncio.Task] = [
        asyncio.create_task(hourly_jobs()),
        asyncio.create_task(scheduler_jobs()),
    ]
    if bot:
        tasks.append(asyncio.create_task(dp.start_polling(bot, handle_signals=False)))

    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if bot:
            await bot.session.close()


app = FastAPI(title="RKIFY SHOP", lifespan=lifespan)

if WEBAPP_DIR.exists():
    app.mount("/webapp", StaticFiles(directory=str(WEBAPP_DIR)), name="webapp")


@app.get("/", response_class=HTMLResponse)
async def root_page() -> Response:
    idx = WEBAPP_DIR / "index.html"
    if idx.exists():
        return FileResponse(str(idx))
    return HTMLResponse("<h3>RKIFY SHOP API is running</h3>")


@app.get("/api/health")
async def api_health() -> dict[str, Any]:
    return {"ok": True, "service": "RKIFY SHOP"}


@app.get("/api/bootstrap")
async def api_bootstrap(x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    products = await core.q("SELECT * FROM products WHERE active = 1 ORDER BY id DESC", fetch="all")
    statuses = await core.q("SELECT * FROM statuses ORDER BY sort_order ASC", fetch="all")
    return {
        "user": {
            "tg_id": user.get("tg_id"),
            "name": user.get("full_name") or user.get("username") or "User",
            "role": user.get("role") or "staff",
        },
        "products": products,
        "statuses": statuses,
    }


@app.post("/api/clients")
async def api_create_client(request: Request, x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    payload = await request.json()
    created = await core.create_client(int(user["tg_id"]), payload)
    return created


@app.get("/api/clients")
async def api_list_clients(q: str = "", x_init_data: str | None = Header(default=None)) -> list[dict[str, Any]]:
    user = await resolve_api_user(x_init_data)
    uid = int(user["tg_id"])
    adm = await core.is_admin(uid)
    query = clean_text(q)

    if query:
        like = f"%{query}%"
        if adm:
            return await core.q(
                """
                SELECT * FROM clients
                WHERE fio LIKE ? OR phone LIKE ? OR username LIKE ? OR ttn LIKE ? OR CAST(id AS TEXT) = ?
                ORDER BY id DESC LIMIT 100
                """,
                (like, like, like, like, query),
                fetch="all",
            )
        return await core.q(
            """
            SELECT * FROM clients
            WHERE staff_tg_id = ?
              AND (fio LIKE ? OR phone LIKE ? OR username LIKE ? OR ttn LIKE ? OR CAST(id AS TEXT) = ?)
            ORDER BY id DESC LIMIT 100
            """,
            (uid, like, like, like, like, query),
            fetch="all",
        )

    if adm:
        return await core.q("SELECT * FROM clients ORDER BY id DESC LIMIT 100", fetch="all")
    return await core.q("SELECT * FROM clients WHERE staff_tg_id = ? ORDER BY id DESC LIMIT 100", (uid,), fetch="all")


@app.post("/api/clients/{client_id}/status")
async def api_client_status(client_id: int, request: Request, x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    payload = await request.json()
    new_status = clean_text(payload.get("status"))
    ttn = payload.get("ttn")
    try:
        return await core.set_client_status(client_id, new_status, ttn=ttn, actor_tg_id=int(user["tg_id"]))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/cabinet")
async def api_cabinet(x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    return await core.cabinet_data(int(user["tg_id"]))


@app.get("/api/stats")
async def api_stats(days: int | None = None, x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    if not await core.is_admin(int(user["tg_id"])):
        raise HTTPException(status_code=403, detail="Admin only")
    return await core.stats(days)


@app.post("/api/products")
async def api_add_product(request: Request, x_init_data: str | None = Header(default=None)) -> dict[str, Any]:
    user = await resolve_api_user(x_init_data)
    if not await core.is_admin(int(user["tg_id"])):
        raise HTTPException(status_code=403, detail="Admin only")
    payload = await request.json()
    name = clean_text(payload.get("name"))
    if not name:
        raise HTTPException(status_code=400, detail="Назва обов'язкова")
    price = float(payload.get("price") or 0)
    payout = float(payload.get("payout") or 0)
    stock = int(payload.get("stock") or 0)
    pid = await core.q(
        "INSERT INTO products (name, price, payout, stock, active) VALUES (?, ?, ?, ?, 1)",
        (name, price, payout, stock),
        fetch="none",
    )
    return {"id": pid, "name": name, "price": price, "payout": payout, "stock": stock}


@app.get("/api/extra/top")
async def api_extra_top() -> dict[str, Any]:
    rows = await core.q(
        """
        SELECT u.full_name AS name, u.username, COUNT(c.id) AS sales
        FROM clients c
        LEFT JOIN users u ON u.tg_id = c.staff_tg_id
        WHERE c.status = 'done'
        GROUP BY c.staff_tg_id
        ORDER BY sales DESC LIMIT 5
        """,
        fetch="all",
    )
    return {"top_staff": rows}


@app.get("/api/extra/rules")
async def api_extra_rules() -> dict[str, Any]:
    rows = await core.q("SELECT * FROM bonus_rules WHERE active = 1 ORDER BY id ASC", fetch="all")
    rules = [
        {
            "title": r["title"],
            "condition": r["condition_text"],
            "bonus": r["bonus_amount"],
        }
        for r in rows
    ]
    return {"rules": rules}


@app.get("/api/extra/templates")
async def api_extra_templates() -> dict[str, Any]:
    rows = await core.q("SELECT * FROM templates ORDER BY code ASC", fetch="all")
    return {"templates": rows}


@app.get("/api/export/xlsx")
async def api_export_xlsx(days: int | None = None, x_init_data: str | None = Header(default=None)) -> StreamingResponse:
    user = await resolve_api_user(x_init_data)
    if not await core.is_admin(int(user["tg_id"])):
        raise HTTPException(status_code=403, detail="Admin only")
    data = await build_xlsx_bytes(days)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=report.xlsx"},
    )


@app.get("/api/export/csv")
async def api_export_csv(x_init_data: str | None = Header(default=None)) -> StreamingResponse:
    user = await resolve_api_user(x_init_data)
    if not await core.is_admin(int(user["tg_id"])):
        raise HTTPException(status_code=403, detail="Admin only")
    data = await build_csv_bytes()
    return StreamingResponse(
        io.BytesIO(data),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=clients.csv"},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app_bundle:app", host="0.0.0.0", port=port, reload=False)
