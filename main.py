RKIFY SHOP — Telegram-бот + Mini App (v2.1, перевірений). Увесь код в одному файлі.
Кожен блок — окремий файл: створіть такі ж папки/файли й вставте вміст. app/__init__.py — порожній файл; папка data/ — порожня.

==================================================================
ФАЙЛ: README.md
==================================================================
# RKIFY SHOP — Telegram-бот + Mini App для команди продажів

Один процес запускає: Telegram-бота (aiogram 3), API (FastAPI) і Mini App (`webapp/index.html`). База — SQLite (`data/shop.db`).

## Запуск
Потрібен Python 3.10+ (рекомендовано 3.12). Команди виконуйте з папки проєкту (там, де `main.py`).
1. `python -m venv venv && source venv/bin/activate` (Windows: `venv\Scripts\activate`)
2. `pip install -r requirements.txt`
3. `cp .env.example .env` і заповніть:
   - `BOT_TOKEN` — токен з @BotFather
   - `ADMIN_IDS` — ваш Telegram ID (дізнатись: @userinfobot)
   - `WEBAPP_URL` — публічна HTTPS-адреса сервера (див. нижче)
4. `python main.py` (слухає порт 8000)

## HTTPS для Mini App
Telegram приймає лише HTTPS. Локально: `cloudflared tunnel --url http://localhost:8000` (або `ngrok http 8000`) —
отриману адресу вставте в `WEBAPP_URL`. На VPS — Nginx/Caddy з доменом і сертифікатом, проксі на `127.0.0.1:8000`.

## Налаштування в @BotFather
- `/newbot` — створіть бота, візьміть токен
- `/setcommands` → `start - Головне меню`, `find - Пошук`, `stats - Статистика (адмін)`, `export - Експорт CSV`, `backup - Бекап`
- `/mybots` → ваш бот → **Bot Settings → Menu Button → Configure menu button** → вставте `WEBAPP_URL`, назва «📱 Mini App»
  (кнопка Mini App також є в самому меню бота)

## Перший старт
Напишіть боту `/start` з акаунта з `ADMIN_IDS` — ви адмін. Співробітники: вони натискають «Подати заявку» → ви «Прийняти»,
або `/add @username`. Список усіх команд — «🛠 Адмін → ❔ Команди».

## Що вже заповнено
Статуси (з ТТН та авто-нарахуванням при «Успішно забрано»), 3 товари (ANC LX-10 — 680/100 грн, годинник, худі) із рекламними
текстами й скриптами, 5 шаблонів повідомлень клієнтам. Усе редагується з бота/Mini App.

## Додатково (v2)
- **Плани й бонуси:** `/rule_add 5 клієнтів за тиждень|success|5|7|200`; бонус видається автоматично раз на період, прогрес — `/plan`
- **Ставки:** загальна `/rate`, на конкретний товар `/staffrate @user 1 150` (пріоритет: товар співробітника → ставка співробітника → виплата товару → стандарт)
- **Нагадування:** посилка «Прибуло на пошту» > 3 дн. → співробітнику, ліди без руху > 24 год → адміну (щогодини; `/remind_run` вручну)
- **Звіти:** `/xlsx [днів]` — Excel на 5 аркушів; `/export` — CSV; `/log` — журнал дій
- **Імпорт:** CSV (`fio,phone,username,city,branch,product,color,staff`) з підписом `/import`
- **Масово:** `/mass_status done 12,15,18`, `/reassign 12 @user`
- **Демо-дані:** `python seed_demo.py` (або `--reset`)
- **Тести:** `pip install pytest && pytest -q` (20 тестів логіки)
- **Docker + HTTPS:** вкажіть домен у `deploy/Caddyfile`, `.env`, потім `docker compose up -d --build`; без Docker — `deploy/rkify.service` (systemd) або `deploy/nginx.conf`

## Структура
```
main.py          запуск бота + API + планувальник (звіт/бекап)
app/core.py      БД, парсер даних, антидубль, баланс, статистика, експорт
app/bot.py       чат-інтерфейс (кнопки, майстер, адмінка)
app/api.py       REST для Mini App (перевірка підпису initData)
webapp/index.html  Mini App: Промо / Клієнт / Заявки / Баланс / Адмін
webapp/extra.js    плани, топ, шаблони, розсилка, налаштування, журнал
app/admin_extra.py додаткові команди (плани, ставки, імпорт, масові дії)
app/api_extra.py   API для розширень Mini App
app/bonus_rules.py бонус-правила; app/reminders.py нагадування
app/xlsx_export.py Excel-звіт; app/middleware.py антифлуд
seed_demo.py, tests/, Dockerfile, docker-compose.yml, deploy/
```
Щоденний звіт: `/setting report_time 21:00`. Бекап: кнопка «💾 Бекап» або автоматично (`/setting auto_backup 1`).
Для PostgreSQL достатньо замінити `q()` у `app/core.py` на asyncpg.

==================================================================
ФАЙЛ: requirements.txt
==================================================================
aiogram==3.13.1
fastapi==0.115.0
uvicorn==0.30.6
aiosqlite==0.20.0
python-dotenv==1.0.1
openpyxl==3.1.5
pytest==8.3.3

==================================================================
ФАЙЛ: .env.example
==================================================================
BOT_TOKEN=123456:ABC...          # токен від @BotFather
ADMIN_IDS=123456789              # ваш Telegram ID (кілька через кому)
WEBAPP_URL=https://your-domain.com   # публічний HTTPS-адрес цього сервера
DB_PATH=data/shop.db
PORT=8000

==================================================================
ФАЙЛ: .gitignore
==================================================================
.env
venv/
__pycache__/
data/*.db
data/backup.db

==================================================================
ФАЙЛ: Makefile
==================================================================
.PHONY: install run test seed docker
install:
	pip install -r requirements.txt
run:
	python main.py
test:
	pytest -q
seed:
	python seed_demo.py
docker:
	docker compose up -d --build

==================================================================
ФАЙЛ: Dockerfile
==================================================================
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /srv/data

EXPOSE 8000
CMD ["python", "main.py"]

==================================================================
ФАЙЛ: docker-compose.yml
==================================================================
# Бот + Mini App + автоматичний HTTPS (Caddy).
# 1) Заповніть .env (BOT_TOKEN, ADMIN_IDS, WEBAPP_URL=https://ВАШ_ДОМЕН)
# 2) Вкажіть домен у deploy/Caddyfile
# 3) docker compose up -d --build
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    environment:
      DB_PATH: /srv/data/shop.db
    volumes:
      - ./data:/srv/data
    expose:
      - "8000"

  caddy:
    image: caddy:2
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./deploy/Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - bot

volumes:
  caddy_data:
  caddy_config:

==================================================================
ФАЙЛ: main.py
==================================================================
import asyncio, os, logging
from contextlib import asynccontextmanager
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
from aiogram import Bot, Dispatcher
from aiogram.types import FSInputFile
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app import core, bot as botmod, api, api_extra, admin_extra, bonus_rules, reminders
from app.middleware import AntiFlood, ErrorLogger

logging.basicConfig(level=logging.INFO)
bot = Bot(os.getenv("BOT_TOKEN"))
dp = Dispatcher()
dp.message.outer_middleware(AntiFlood())
dp.message.outer_middleware(ErrorLogger())
dp.callback_query.outer_middleware(ErrorLogger())
dp.include_router(admin_extra.router)  # спочатку спеціальні команди
dp.include_router(botmod.router)       # потім загальний вільний текст


async def hourly_jobs():
    """Щогодини: бонус-правила за планами та нагадування."""
    while True:
        await asyncio.sleep(3600)
        try:
            await bonus_rules.evaluate()
            await reminders.run_all()
        except Exception:
            logging.exception("hourly_jobs")


async def scheduler():
    """Щоденний авто-звіт і бекап адмінам у вибраний час."""
    while True:
        await asyncio.sleep(30)
        try:
            t, today = datetime.now().strftime("%H:%M"), datetime.now().strftime("%Y-%m-%d")
            if t == await core.setting("report_time") and today != await core.setting("last_report"):
                await core.setting("last_report", today)
                await core.notify_admins(core.stats_text(await core.stats(1), "Звіт за сьогодні"))
                if datetime.now().weekday() == 6:
                    await core.notify_admins(core.stats_text(await core.stats(7), "Тижневий звіт"))
                if await core.setting("auto_backup") == "1":
                    path = core.backup()
                    for a in await core.admins():
                        await bot.send_document(a["tg_id"], FSInputFile(path), caption="💾 Авто-бекап")
        except Exception:
            logging.exception("scheduler")


@asynccontextmanager
async def lifespan(app):
    await core.init()
    core.BOT = bot
    tasks = [asyncio.create_task(dp.start_polling(bot, handle_signals=False)), asyncio.create_task(scheduler()), asyncio.create_task(hourly_jobs())]
    yield
    for t in tasks:
        t.cancel()
    await bot.session.close()


app = FastAPI(lifespan=lifespan)
app.include_router(api.router)
app.include_router(api_extra.router)
app.mount("/", StaticFiles(directory="webapp", html=True), name="webapp")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)))

==================================================================
ФАЙЛ: seed_demo.py
==================================================================
"""Заповнення бази демо-даними: співробітники, клієнти в різних статусах, виплати, плани.

Запуск:  python seed_demo.py          (додає демо, якщо ще немає)
         python seed_demo.py --reset  (видаляє базу й створює заново)
"""
import asyncio
import os
import sys

from dotenv import load_dotenv

load_dotenv()

from app import bonus_rules, core  # noqa: E402

STAFF = [
    # tg_id, username, name, tags, group, rate
    (900000001, "olena_sales", "Олена К.", "Топ", "Інстаграм", None),
    (900000002, "max_tt", "Максим Т.", "ТікТок", "ТікТок", 120),
    (900000003, "newbie_ira", "Ірина Н.", "Новачок", "Новачки", None),
]

CLIENTS = [
    # staff index, fio, username, phone, city, branch, product index (1-based), color, final status
    (0, "Коваленко Андрій Петрович", "andriy_k", "+380671112233", "Київ", "Відділення 12", 1, "чорний", "done"),
    (0, "Мельник Оксана Іванівна", "oksana_m", "+380502223344", "Львів", "Поштомат 4501", 1, "білий", "done"),
    (0, "Шевченко Дмитро", "dima_sh", "+380933334455", "Одеса", "Відділення 5", 2, "", "sent"),
    (1, "Бондаренко Юлія", "yulia_b", "+380974445566", "Харків", "Відділення 33", 1, "чорний", "done"),
    (1, "Ткачук Роман", "roman_t", "+380685556677", "Дніпро", "Відділення 8", 3, "сірий", "arrived"),
    (1, "Кравченко Світлана", "sveta_k", "+380736667788", "Запоріжжя", "Відділення 2", 1, "", "notpicked"),
    (2, "Олійник Богдан", "bogdan_o", "+380637778899", "Вінниця", "Відділення 1", 1, "білий", "work"),
    (2, "Лисенко Марія", "maria_l", "+380998889900", "Полтава", "Поштомат 120", 2, "", "new"),
]

PATH = {
    "done": ["work", "wait", "sent", "arrived", "done"],
    "sent": ["work", "wait", "sent"],
    "arrived": ["work", "wait", "sent", "arrived"],
    "notpicked": ["work", "wait", "sent", "arrived", "notpicked"],
    "work": ["work"],
    "new": [],
}


async def main(reset=False):
    if reset and os.path.exists(core.DB):
        os.remove(core.DB)
    await core.init()
    if await core.q("SELECT 1 FROM users WHERE tg_id=?", (STAFF[0][0],), one=True):
        print("Демо-дані вже є (використайте --reset, щоб почати заново).")
        return
    users = []
    for tg, un, name, tags, grp, rate in STAFF:
        await core.q(
            "INSERT INTO users(tg_id,username,name,status,tags,grp,rate,created) VALUES(?,?,?,?,?,?,?,?)",
            (tg, un, name, "active", tags, grp, rate, core.now()),
            commit=True,
        )
        users.append(await core.q("SELECT * FROM users WHERE tg_id=?", (tg,), one=True))
    for si, fio, un, ph, city, br, pi, color, final in CLIENTS:
        cid = await core.create_client(
            users[si], dict(fio=fio, username=un, phone=ph, city=city, branch=br, product_id=pi, color=color), notify=False
        )
        for code in PATH[final]:
            note = "ТТН" if code == "sent" else ""
            if code == "sent":
                note = "20450123456789"
            if code == "notpicked":
                note = "не відповідає"
            await core.set_status(cid, code, by="seed", note=note)
    await bonus_rules.add_rule("2 успішні за тиждень", "success", 2, 7, 200)
    await bonus_rules.add_rule("5 клієнтів за тиждень", "clients", 5, 7, 150)
    await core.add_ledger(users[0]["id"], -100, "payout", "демо-виплата")
    print("Готово: 3 співробітники, 8 клієнтів, 2 плани. Видайте бонуси командою /rule_run.")


if __name__ == "__main__":
    asyncio.run(main("--reset" in sys.argv))

==================================================================
ФАЙЛ: app/core.py
==================================================================
import aiosqlite, os, re, io, csv, json, sqlite3
from datetime import datetime, timedelta

DB = os.getenv("DB_PATH", "data/shop.db")
BOT = None  # встановлюється в main.py


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER UNIQUE, username TEXT, name TEXT,
 role TEXT DEFAULT 'staff', status TEXT DEFAULT 'pending', tags TEXT DEFAULT '', grp TEXT DEFAULT '', rate INTEGER,
 details TEXT DEFAULT '', created TEXT);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT DEFAULT '', price INTEGER DEFAULT 0,
 payout INTEGER DEFAULT 0, stock INTEGER DEFAULT 0, short TEXT DEFAULT '', full TEXT DEFAULT '', ad_ig TEXT DEFAULT '',
 ad_tt TEXT DEFAULT '', ad_tg TEXT DEFAULT '', hashtags TEXT DEFAULT '', media TEXT DEFAULT '', faq TEXT DEFAULT '', hidden INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS statuses(code TEXT PRIMARY KEY, title TEXT, kind TEXT, pos INTEGER);
CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER, username TEXT, phone TEXT, fio TEXT,
 city TEXT, branch TEXT, product_id INTEGER, color TEXT, status TEXT DEFAULT 'new', ttn TEXT DEFAULT '', note TEXT DEFAULT '',
 payout INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS client_files(id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER, file_id TEXT);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER, ts TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER, amount INTEGER, kind TEXT, client_id INTEGER, comment TEXT DEFAULT '', ts TEXT);
CREATE TABLE IF NOT EXISTS payout_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER, amount INTEGER, details TEXT, status TEXT DEFAULT 'new', ts TEXT);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS templates(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS staff_rates(staff_id INTEGER, product_id INTEGER, rate INTEGER, PRIMARY KEY(staff_id, product_id));
CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, metric TEXT, threshold INTEGER, days INTEGER, bonus INTEGER, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS rule_awards(rule_id INTEGER, staff_id INTEGER, bucket INTEGER, ts TEXT, PRIMARY KEY(rule_id, staff_id, bucket));
CREATE TABLE IF NOT EXISTS reminders_sent(client_id INTEGER, kind TEXT, ts TEXT, PRIMARY KEY(client_id, kind));
"""

STATUSES = [("new", "🆕 Новий лід", "active"), ("work", "📞 Зв'язалися / В обробці", "active"),
            ("wait", "💳 Очікує оплати / Накладений", "active"), ("sent", "🚚 Відправлено", "ttn"),
            ("arrived", "📬 Прибуло на пошту", "active"), ("done", "✅ Успішно забрано", "success"),
            ("cancel", "❌ Скасовано", "fail"), ("notpicked", "🚫 Не забрали", "fail"), ("return", "↩️ Повернення", "fail")]

TEMPLATES = [("Запит даних отримувача", "Доброго дня! Для оформлення замовлення напишіть, будь ласка: ПІБ, телефон, місто та відділення/поштомат Нової пошти."),
             ("Оплата", "Замовлення сформовано ✅ Оплата: накладений платіж при отриманні на пошті. Підтверджуєте?"),
             ("ТТН", "Ваше замовлення відправлено 🚚 ТТН: {ttn}. Відстежити можна в застосунку Нової пошти."),
             ("Нагадування забрати", "Нагадуємо: ваша посилка вже чекає на пошті 📬 Заберіть її, будь ласка, протягом 5 днів."),
             ("Допродаж", "Дякуємо за покупку! 🎧 До навушників можемо запропонувати чохол та кабель зі знижкою — цікаво?")]

PRODUCTS = [
    ("Навушники ANC LX-10", "Електроніка", 680, 100, 50, "Бездротові навушники з активним шумозаглушенням",
     "ANC LX-10: Bluetooth 5.3, активне шумозаглушення, до 30 год роботи, швидка зарядка USB-C, мікрофон для дзвінків.",
     "🎧 ANC LX-10 — тиша навколо, музика всередині. Шумозаглушення, 30 год звуку, лише 680 грн. Пиши в DM!",
     "Шумозаглушення за 680 грн? Так. ANC LX-10 — 30 год, Bluetooth 5.3. Замовляй у DM 👇",
     "🎧 ANC LX-10 — 680 грн. Наложка, відправка день у день. Пишіть!",
     "#навушники #anc #lx10 #bluetooth #rkify",
     "Ціна?|680 грн.\nОплата?|Накладений платіж на Новій пошті.\nГарантія?|14 днів на обмін/повернення, гарантія від магазину.\nДорого|Це 30 год автономності й ANC — аналоги коштують удвічі більше."),
    ("Смарт-годинник S9", "Електроніка", 890, 120, 20, "Смарт-годинник з пульсометром", "AMOLED, пульс, кроки, сповіщення.",
     "⌚ S9 — стильно й розумно. 890 грн.", "⌚ Смарт-годинник S9 всього 890 грн!", "⌚ S9 — 890 грн, наложка.", "#годинник #smartwatch #rkify", "Ціна?|890 грн."),
    ("Худі Oversize", "Одяг", 950, 150, 30, "Худі оверсайз, унісекс", "Щільний фліс, розміри S–XXL.",
     "🧥 Худі Oversize — 950 грн. Розміри S–XXL.", "🧥 Худі, яке ти не знімеш. 950 грн.", "🧥 Худі Oversize 950 грн.", "#худі #oversize #одяг #rkify", "Розмір?|S–XXL, допоможемо підібрати.")]


async def q(sql, args=(), one=False, commit=False):
    async with aiosqlite.connect(DB, timeout=30) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(sql, args)
        if commit:
            await db.commit()
            return cur.lastrowid
        rows = [dict(r) for r in await cur.fetchall()]
        return (rows[0] if rows else None) if one else rows


async def init():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    async with aiosqlite.connect(DB, timeout=30) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.executescript(SCHEMA)
        await db.commit()
    if not await q("SELECT 1 FROM statuses LIMIT 1"):
        for i, (c, t, k) in enumerate(STATUSES):
            await q("INSERT INTO statuses VALUES(?,?,?,?)", (c, t, k, i), commit=True)
    if not await q("SELECT 1 FROM products LIMIT 1"):
        for p in PRODUCTS:
            await q("INSERT INTO products(name,category,price,payout,stock,short,full,ad_ig,ad_tt,ad_tg,hashtags,faq) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", p, commit=True)
    if not await q("SELECT 1 FROM templates LIMIT 1"):
        for t in TEMPLATES:
            await q("INSERT INTO templates(title,body) VALUES(?,?)", t, commit=True)
    for k, v in (("default_payout", "100"), ("report_time", "21:00"), ("low_stock", "5"), ("last_report", ""), ("auto_backup", "1"), ("remind_days", "3")):
        await q("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v), commit=True)


async def setting(k, v=None):
    if v is not None:
        await q("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)), commit=True)
        return v
    r = await q("SELECT v FROM settings WHERE k=?", (k,), one=True)
    return r["v"] if r else ""


async def notify(tg_id, text, **kw):
    if BOT and tg_id:
        try:
            await BOT.send_message(tg_id, text, **kw)
        except Exception:
            pass


async def admins():
    return await q("SELECT * FROM users WHERE role='admin' AND status='active' AND tg_id IS NOT NULL")


async def notify_admins(text, **kw):
    for a in await admins():
        await notify(a["tg_id"], text, **kw)


# ---------- користувачі ----------
async def start_user(tg, admin_ids):
    """Повертає рядок користувача (створює/прив'язує за потреби); None якщо невідомий."""
    uname = (tg.username or "").lower()
    name = " ".join(x for x in [tg.first_name, tg.last_name] if x)
    u = await q("SELECT * FROM users WHERE tg_id=?", (tg.id,), one=True)
    if not u and uname:
        u = await q("SELECT * FROM users WHERE tg_id IS NULL AND username=?", (uname,), one=True)
        if u:
            await q("UPDATE users SET tg_id=? WHERE id=?", (tg.id, u["id"]), commit=True)
    if not u and tg.id in admin_ids:
        await q("INSERT INTO users(tg_id,username,name,role,status,created) VALUES(?,?,?,?,?,?)", (tg.id, uname, name, "admin", "active", now()), commit=True)
    if tg.id in admin_ids:
        await q("UPDATE users SET role='admin',status='active' WHERE tg_id=?", (tg.id,), commit=True)
    if u or tg.id in admin_ids:
        await q("UPDATE users SET username=?,name=? WHERE tg_id=?", (uname, name, tg.id), commit=True)
    return await q("SELECT * FROM users WHERE tg_id=?", (tg.id,), one=True)


async def apply_user(tg):
    uname = (tg.username or "").lower()
    name = " ".join(x for x in [tg.first_name, tg.last_name] if x)
    await q("INSERT OR IGNORE INTO users(tg_id,username,name,status,created) VALUES(?,?,?,?,?)", (tg.id, uname, name, "pending", now()), commit=True)
    return await q("SELECT * FROM users WHERE tg_id=?", (tg.id,), one=True)


async def resolve(arg):
    arg = arg.strip()
    if arg.lstrip("@").isdigit() and not arg.startswith("@"):
        return await q("SELECT * FROM users WHERE tg_id=? OR id=?", (int(arg), -1), one=True)
    return await q("SELECT * FROM users WHERE username=?", (arg.lstrip("@").lower(),), one=True)


async def add_staff(arg):
    u = await resolve(arg)
    if u:
        await q("UPDATE users SET status='active' WHERE id=?", (u["id"],), commit=True)
        return u
    if arg.lstrip("@").isdigit():
        await q("INSERT INTO users(tg_id,status,created) VALUES(?,?,?)", (int(arg), "active", now()), commit=True)
    else:
        await q("INSERT INTO users(username,status,created) VALUES(?,?,?)", (arg.lstrip("@").lower(), "active", now()), commit=True)
    return await resolve(arg)


# ---------- парсер ----------
LABELS = {"піб": "fio", "фіо": "fio", "пib": "fio", "імя": "fio", "ім'я": "fio", "телефон": "phone", "тел": "phone", "місто": "city",
          "відділення": "branch", "поштомат": "branch", "нп": "branch", "товар": "product", "колір": "color"}


def normphone(s):
    d = re.sub(r"\D", "", s)
    if len(d) == 10 and d.startswith("0"):
        return "+38" + d
    if len(d) == 12 and d.startswith("38"):
        return "+" + d
    return s.strip()


def parse_text(t):
    d = {}
    for line in t.splitlines():
        m = re.match(r"\s*([^:—\-]{2,15})\s*[:—\-]\s*(.+)", line)
        if m and m.group(1).strip().lower().rstrip(".") in LABELS:
            d[LABELS[m.group(1).strip().lower().rstrip(".")]] = m.group(2).strip()
    u = re.search(r"@([A-Za-z0-9_]{4,32})", t)
    if u:
        d["username"] = u.group(1).lower()
    if not d.get("phone"):
        p = re.search(r"(?:\+?38)?\s*\(?0\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}", t)
        if p:
            d["phone"] = p.group(0)
    if d.get("phone"):
        d["phone"] = normphone(d["phone"])
    if not d.get("city"):
        m = re.search(r"(?:м\.|місто)\s*([А-ЯІЇЄҐA-Z][\w'\-]+)", t)
        if m:
            d["city"] = m.group(1)
    if not d.get("branch"):
        m = re.search(r"((?:відділення|поштомат|вд\.?)\s*№?\s*\d+)", t, re.I)
        if m:
            d["branch"] = m.group(1)
    if not d.get("fio"):
        m = re.search(r"\b([А-ЯІЇЄҐ][а-яіїєґ']{2,}\s+[А-ЯІЇЄҐ][а-яіїєґ']{2,}(?:\s+[А-ЯІЇЄҐ][а-яіїєґ']{2,})?)\b", t)
        if m:
            d["fio"] = m.group(1)
    return d


async def match_product(d, text):
    prods = await q("SELECT * FROM products WHERE hidden=0")
    hint = (d.get("product") or "").lower()
    for p in prods:
        n = p["name"].lower()
        if n in text.lower() or (hint and (hint in n or n in hint)):
            return p
    return None


async def find_dupes(username, phone, exclude=0):
    if not username and not phone:
        return []
    return await q("""SELECT c.*,u.name sname,u.username suser FROM clients c LEFT JOIN users u ON u.id=c.staff_id
        WHERE c.id!=? AND ((?!='' AND c.username=?) OR (?!='' AND c.phone=?))""", (exclude, username or "", username or "", phone or "", phone or ""))


# ---------- клієнти ----------
async def payout_for(staff, product_id):
    p = await q("SELECT * FROM products WHERE id=?", (product_id,), one=True) if product_id else None
    if staff and product_id:
        sr = await q("SELECT rate FROM staff_rates WHERE staff_id=? AND product_id=?", (staff["id"], product_id), one=True)
        if sr:
            return sr["rate"]
    if staff and staff.get("rate"):
        return staff["rate"]
    if p and p["payout"]:
        return p["payout"]
    return int(await setting("default_payout") or 0)


async def create_client(staff, d, files=(), notify=True):
    pay = await payout_for(staff, d.get("product_id"))
    cid = await q("INSERT INTO clients(staff_id,username,phone,fio,city,branch,product_id,color,payout,created) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (staff["id"], d.get("username", ""), d.get("phone", ""), d.get("fio", ""), d.get("city", ""), d.get("branch", ""),
                   d.get("product_id"), d.get("color", ""), pay, now()), commit=True)
    for f in files:
        await q("INSERT INTO client_files(client_id,file_id) VALUES(?,?)", (cid, f), commit=True)
    await hist(cid, f"Створено співробітником {staff.get('name') or staff.get('username')}")
    c = await get_client(cid)
    if notify:
        await notify_admins(f"🆕 Новий клієнт #{cid} від {staff.get('name') or staff.get('username')}\n{card_text(c)}")
    return cid


async def audit(actor, action, detail=""):
    await q("INSERT INTO audit(ts,actor,action,detail) VALUES(?,?,?,?)", (now(), str(actor), action, detail), commit=True)


async def hist(cid, text):
    await q("INSERT INTO history(client_id,ts,text) VALUES(?,?,?)", (cid, now(), text), commit=True)


async def get_client(cid):
    return await q("""SELECT c.*,p.name pname,p.price pprice,u.name sname,u.username suser,u.tg_id stg FROM clients c
        LEFT JOIN products p ON p.id=c.product_id LEFT JOIN users u ON u.id=c.staff_id WHERE c.id=?""", (cid,), one=True)


def card_text(c):
    return (f"👤 {c.get('fio') or '—'}\n@{c.get('username') or '—'} | {c.get('phone') or '—'}\n🏙 {c.get('city') or '—'}, {c.get('branch') or '—'}\n"
            f"📦 {c.get('pname') or '—'} {c.get('color') or ''}\n📌 {c['status']}" + (f" | ТТН {c['ttn']}" if c.get('ttn') else "") +
            f"\n💰 Виплата: {c['payout']} грн")


async def status_title(code):
    s = await q("SELECT title FROM statuses WHERE code=?", (code,), one=True)
    return s["title"] if s else code


async def set_status(cid, code, by="адмін", note=""):
    st = await q("SELECT * FROM statuses WHERE code=?", (code,), one=True)
    c = await get_client(cid)
    if not st or not c:
        return None
    ttn = note if st["kind"] == "ttn" and note else c["ttn"]
    await q("UPDATE clients SET status=?,ttn=? WHERE id=?", (code, ttn, cid), commit=True)
    await hist(cid, f"Статус → {st['title']} ({by})" + (f": {note}" if note else ""))
    await audit(by, "status", f"#{cid} {c['status']} → {code}" + (f" ({note})" if note else ""))
    if st["kind"] == "fail" and note:
        await q("UPDATE clients SET note=? WHERE id=?", (note, cid), commit=True)
    acc = await q("SELECT 1 FROM ledger WHERE client_id=? AND kind='accrual'", (cid,), one=True)
    rev = await q("SELECT 1 FROM ledger WHERE client_id=? AND kind='reversal'", (cid,), one=True)
    msg = f"📣 Клієнт #{cid} ({c['fio'] or c['username'] or c['phone']}): {st['title']}" + (f"\nТТН: {ttn}" if st["kind"] == "ttn" else "")
    if st["kind"] == "success" and not acc:
        await q("INSERT INTO ledger(staff_id,amount,kind,client_id,comment,ts) VALUES(?,?,?,?,?,?)", (c["staff_id"], c["payout"], "accrual", cid, "Клієнта забрано", now()), commit=True)
        msg += f"\n💰 Нараховано {c['payout']} грн"
        if c["product_id"]:
            await q("UPDATE products SET stock=MAX(stock-1,0) WHERE id=?", (c["product_id"],), commit=True)
            await low_stock(c["product_id"])
    if st["kind"] != "success" and acc and not rev:
        await q("INSERT INTO ledger(staff_id,amount,kind,client_id,comment,ts) VALUES(?,?,?,?,?,?)", (c["staff_id"], -c["payout"], "reversal", cid, "Скасування виплати", now()), commit=True)
        msg += f"\n⚠️ Виплату {c['payout']} грн скасовано"
    if note and st["kind"] == "fail":
        msg += f"\nПричина: {note}"
    await notify(c["stg"], msg)
    return c


async def low_stock(pid):
    p = await q("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if p and p["stock"] <= int(await setting("low_stock") or 5):
        await notify_admins(f"⚠️ Закінчується товар «{p['name']}»: залишок {p['stock']}")


# ---------- фінанси ----------
async def balance(uid):
    done = (await q("SELECT COALESCE(SUM(amount),0) s FROM ledger WHERE staff_id=? AND kind!='payout'", (uid,), one=True))["s"]
    paid = (await q("SELECT COALESCE(SUM(-amount),0) s FROM ledger WHERE staff_id=? AND kind='payout'", (uid,), one=True))["s"]
    pend = (await q("""SELECT COALESCE(SUM(c.payout),0) s FROM clients c JOIN statuses s ON s.code=c.status
        WHERE c.staff_id=? AND s.kind IN('active','ttn')""", (uid,), one=True))["s"]
    return {"pending": pend, "due": done - paid, "paid": paid}


async def rating(uid):
    rows = await q("""SELECT staff_id,COUNT(*) n FROM clients WHERE status='done' GROUP BY staff_id ORDER BY n DESC""")
    for i, r in enumerate(rows, 1):
        if r["staff_id"] == uid:
            return i, len(rows)
    return None, len(rows)


async def cabinet(u):
    b = await balance(u["id"])
    tot = (await q("SELECT COUNT(*) n FROM clients WHERE staff_id=?", (u["id"],), one=True))["n"]
    act = (await q("SELECT COUNT(*) n FROM clients c JOIN statuses s ON s.code=c.status WHERE c.staff_id=? AND s.kind IN('active','ttn')", (u["id"],), one=True))["n"]
    ok = (await q("SELECT COUNT(*) n FROM clients WHERE staff_id=? AND status='done'", (u["id"],), one=True))["n"]
    r, n = await rating(u["id"])
    return {**b, "total": tot, "active": act, "success": ok, "rank": r, "team": n}


async def stats(days=7):
    since = "1970-01-01 00:00:00" if not days else (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    tot = (await q("SELECT COUNT(*) n FROM clients WHERE created>=?", (since,), one=True))["n"]
    ok = await q("SELECT COUNT(*) n, COALESCE(SUM(p.price),0) rev FROM clients c LEFT JOIN products p ON p.id=c.product_id WHERE c.status='done' AND c.created>=?", (since,), one=True)
    exp = (await q("SELECT COALESCE(SUM(amount),0) s FROM ledger WHERE kind IN('accrual','reversal','bonus','penalty') AND ts>=?", (since,), one=True))["s"]
    top_p = await q("SELECT p.name,COUNT(*) n FROM clients c JOIN products p ON p.id=c.product_id WHERE c.status='done' AND c.created>=? GROUP BY p.id ORDER BY n DESC LIMIT 5", (since,))
    top_s = await q("SELECT u.name,u.username,COUNT(*) n FROM clients c JOIN users u ON u.id=c.staff_id WHERE c.status='done' AND c.created>=? GROUP BY u.id ORDER BY n DESC LIMIT 5", (since,))
    return {"clients": tot, "sales": ok["n"], "conv": round(ok["n"] * 100 / tot, 1) if tot else 0, "revenue": ok["rev"], "expenses": exp,
            "profit": ok["rev"] - exp, "top_products": top_p, "top_staff": top_s}


def stats_text(s, title):
    t = (f"📊 {title}\nКлієнтів: {s['clients']} | Продажів: {s['sales']} | Конверсія: {s['conv']}%\nОборот: {s['revenue']} грн | Виплати: {s['expenses']} грн | Прибуток: {s['profit']} грн\n")
    if s["top_products"]:
        t += "\n🏆 Товари:\n" + "\n".join(f"{i}. {p['name']} — {p['n']}" for i, p in enumerate(s["top_products"], 1))
    if s["top_staff"]:
        t += "\n\n👥 Співробітники:\n" + "\n".join(f"{i}. {p['name'] or '@' + (p['username'] or '')} — {p['n']}" for i, p in enumerate(s["top_staff"], 1))
    return t


async def add_ledger(uid, amount, kind, comment=""):
    await audit("system", kind, f"staff={uid} amount={amount} {comment}")
    await q("INSERT INTO ledger(staff_id,amount,kind,comment,ts) VALUES(?,?,?,?,?)", (uid, amount, kind, comment, now()), commit=True)


async def export_csv():
    rows = await q("""SELECT c.id,c.created,u.name staff,c.fio,c.username,c.phone,c.city,c.branch,p.name product,c.status,c.ttn,c.payout
        FROM clients c LEFT JOIN users u ON u.id=c.staff_id LEFT JOIN products p ON p.id=c.product_id ORDER BY c.id""")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "створено", "співробітник", "ПІБ", "username", "телефон", "місто", "відділення", "товар", "статус", "ТТН", "виплата"])
    for r in rows:
        w.writerow(list(r.values()))
    return ("\ufeff" + out.getvalue()).encode("utf-8")


def backup(path="data/backup.db"):
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(path)
    src.backup(dst)
    dst.close()
    src.close()
    return path

==================================================================
ФАЙЛ: app/bot.py
==================================================================
import os, html
from aiogram import Router, F, Bot
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup,
                           KeyboardButton, WebAppInfo, BufferedInputFile, FSInputFile)
from . import core

ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x]
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
router = Router()
E = html.escape


class S(StatesGroup):
    wiz = State()
    payout_details = State()
    status_note = State()
    payout_done = State()
    note = State()


def ib(rows):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in r] for r in rows])


def menu(u):
    rows = []
    if WEBAPP_URL:
        rows.append([KeyboardButton(text="📱 Mini App", web_app=WebAppInfo(url=WEBAPP_URL))])
    rows += [[KeyboardButton(text="➕ Новий клієнт"), KeyboardButton(text="📋 Мої заявки")],
             [KeyboardButton(text="💰 Баланс"), KeyboardButton(text="📦 Промо")],
             [KeyboardButton(text="🧰 Шаблони"), KeyboardButton(text="👤 Кабінет")]]
    if u["role"] == "admin":
        rows.append([KeyboardButton(text="🛠 Адмін")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


async def me(m):
    u = await core.q("SELECT * FROM users WHERE tg_id=?", (m.from_user.id,), one=True)
    return u if u and u["status"] == "active" else None


async def need_admin(m):
    u = await me(m)
    return u if u and u["role"] == "admin" else None


# ---------- старт / заявка ----------
@router.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    u = await core.start_user(m.from_user, ADMIN_IDS)
    if not u:
        return await m.answer("👋 Це закрита команда. Щоб приєднатись — подайте заявку.", reply_markup=ib([[("📝 Подати заявку", "apply")]]))
    if u["status"] == "pending":
        return await m.answer("⏳ Заявка на розгляді. Повідомимо, коли її приймуть.")
    if u["status"] != "active":
        return await m.answer("⛔ Доступ тимчасово обмежено. Зверніться до адміна.")
    await m.answer(f"Привіт, {E(u['name'] or 'друже')}! Оберіть дію 👇\nМожна просто кинути дані клієнта одним повідомленням (@username, телефон, ПІБ, місто, відділення, товар).", reply_markup=menu(u))


@router.callback_query(F.data == "apply")
async def apply(c: CallbackQuery):
    u = await core.apply_user(c.from_user)
    if u["status"] == "active":
        return await c.answer("Ви вже в команді, натисніть /start", show_alert=True)
    await c.message.edit_text("✅ Заявку надіслано. Очікуйте відповіді.")
    await core.notify_admins(f"📝 Заявка в команду: {u['name'] or ''} @{u['username'] or '—'} (ID {u['tg_id']})",
                             reply_markup=ib([[("✅ Прийняти", f"ap:ok:{u['id']}"), ("❌ Відхилити", f"ap:no:{u['id']}")]]))


@router.callback_query(F.data.startswith("ap:"))
async def ap(c: CallbackQuery):
    if not await need_admin(c):
        return await c.answer("Лише адмін", show_alert=True)
    _, act, uid = c.data.split(":")
    u = await core.q("SELECT * FROM users WHERE id=?", (int(uid),), one=True)
    st = "active" if act == "ok" else "banned"
    await core.q("UPDATE users SET status=? WHERE id=?", (st, u["id"]), commit=True)
    await c.message.edit_text(c.message.text + ("\n\n✅ Прийнято" if act == "ok" else "\n\n❌ Відхилено"))
    await core.notify(u["tg_id"], "🎉 Вас прийнято в команду! Натисніть /start" if act == "ok" else "😔 Заявку відхилено.")


# ---------- новий клієнт ----------
FIELDS = [("fio", "ПІБ отримувача"), ("phone", "Телефон"), ("username", "@username клієнта (або «-»)"), ("city", "Місто"),
          ("branch", "Відділення / поштомат"), ("color", "Колір (або «-»)")]


async def preview(m, d, files):
    prod = await core.q("SELECT * FROM products WHERE id=?", (d.get("product_id"),), one=True) if d.get("product_id") else None
    dup = await core.find_dupes(d.get("username"), d.get("phone"))
    t = (f"🔍 Перевірте дані:\n👤 {E(d.get('fio') or '—')}\n@{d.get('username') or '—'} | {d.get('phone') or '—'}\n"
         f"🏙 {E(d.get('city') or '—')}, {E(d.get('branch') or '—')}\n📦 {E(prod['name']) if prod else '—'} {E(d.get('color') or '')}\n📎 Файлів: {len(files)}")
    if dup:
        t += "\n\n⚠️ <b>Можливий дубль:</b>\n" + "\n".join(f"#{x['id']} — додав {E(x['sname'] or '@' + (x['suser'] or ''))} {x['created']}" for x in dup[:5])
    rows = []
    if not prod:
        for p in await core.q("SELECT id,name FROM products WHERE hidden=0"):
            rows.append([(f"📦 {p['name']}", f"cp:{p['id']}")])
    rows.append([("✅ Відправити", "cf:ok"), ("❌ Скасувати", "cf:no")])
    await m.answer(t, parse_mode="HTML", reply_markup=ib(rows))


@router.message(F.text == "➕ Новий клієнт")
async def wiz_start(m: Message, state: FSMContext):
    if not await me(m):
        return
    await state.set_state(S.wiz)
    await state.update_data(step=0, d={}, files=[])
    await m.answer("Крок 1/6: " + FIELDS[0][1] + "\n(Або просто надішліть усі дані одним повідомленням)")


@router.message(S.wiz, F.text)
async def wiz_step(m: Message, state: FSMContext):
    data = await state.get_data()
    d, step = data["d"], data["step"]
    if step == 0 and ("\n" in m.text or "@" in m.text) and len(m.text) > 30:
        d.update(core.parse_text(m.text))
        p = await core.match_product(d, m.text)
        if p:
            d["product_id"] = p["id"]
        await state.update_data(d=d)
        await state.set_state(None)
        return await preview(m, d, data["files"])
    d[FIELDS[step][0]] = "" if m.text.strip() == "-" else m.text.strip().lstrip("@") if FIELDS[step][0] == "username" else m.text.strip()
    if FIELDS[step][0] == "phone":
        d["phone"] = core.normphone(d["phone"])
    step += 1
    if step >= len(FIELDS):
        await state.set_state(None)
        await state.update_data(d=d, step=step)
        return await preview(m, d, data["files"])
    await state.update_data(d=d, step=step)
    await m.answer(f"Крок {step + 1}/6: {FIELDS[step][1]}")


@router.callback_query(F.data.startswith("cp:"))
async def pick_product(c: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    d = data.get("d", {})
    d["product_id"] = int(c.data[3:])
    await state.update_data(d=d)
    await c.message.delete()
    await preview(c.message, d, data.get("files", []))


@router.callback_query(F.data.startswith("cf:"))
async def confirm(c: CallbackQuery, state: FSMContext):
    u = await me(c)
    data = await state.get_data()
    if c.data == "cf:no" or not u or not data.get("d"):
        await state.clear()
        return await c.message.edit_text("Скасовано.")
    cid = await core.create_client(u, data["d"], data.get("files", []))
    await state.clear()
    await c.message.edit_text(f"✅ Клієнта #{cid} додано. Статус: 🆕 Новий лід")


async def quick_capture(m: Message, state: FSMContext, text, files):
    d = core.parse_text(text)
    if not (d.get("username") or d.get("phone")):
        return False
    p = await core.match_product(d, text)
    if p:
        d["product_id"] = p["id"]
    await state.update_data(d=d, files=files)
    await preview(m, d, files)
    return True


@router.message(F.photo)
async def photo(m: Message, state: FSMContext):
    u = await me(m)
    if not u:
        return
    fid = m.photo[-1].file_id
    cap = m.caption or ""
    if u["role"] == "admin" and cap.startswith("/media"):
        pid = int(cap.split()[1])
        p = await core.q("SELECT media FROM products WHERE id=?", (pid,), one=True)
        await core.q("UPDATE products SET media=? WHERE id=?", ((p["media"] + "," if p["media"] else "") + "photo:" + fid, pid), commit=True)
        return await m.answer("✅ Фото додано до промо товару")
    cur = await state.get_state()
    if cur == S.payout_done.state:
        return await payout_done(m, state)
    data = await state.get_data()
    if data.get("d") and cur is None:
        files = data.get("files", []) + [fid]
        await state.update_data(files=files)
        return await m.answer(f"📎 Прикріплено ({len(files)})")
    if not await quick_capture(m, state, cap, [fid]):
        await state.update_data(d={}, files=[fid])
        await m.answer("📎 Фото збережено. Тепер надішліть дані клієнта текстом (або натисніть «➕ Новий клієнт»).")


# ---------- мої заявки / картка ----------
async def client_list(uid=None, limit=10, status=None):
    sql = "SELECT c.*,s.title st FROM clients c LEFT JOIN statuses s ON s.code=c.status"
    cond, args = [], []
    if uid:
        cond.append("c.staff_id=?"); args.append(uid)
    if status:
        cond.append("c.status=?"); args.append(status)
    sql += (" WHERE " + " AND ".join(cond) if cond else "") + " ORDER BY c.id DESC LIMIT ?"
    return await core.q(sql, tuple(args) + (limit,))


def list_kb(rows):
    return ib([[(f"#{c['id']} {c['fio'] or c['username'] or c['phone']} — {c['st']}", f"cl:{c['id']}")] for c in rows])


@router.message(F.text == "📋 Мої заявки")
async def my_clients(m: Message):
    u = await me(m)
    if not u:
        return
    rows = await client_list(u["id"] if u["role"] != "admin" else None)
    await m.answer("📋 Останні заявки:" if rows else "Заявок ще немає.", reply_markup=list_kb(rows) if rows else None)


@router.callback_query(F.data.startswith("cl:"))
async def card(c: CallbackQuery):
    u = await me(c)
    cid = int(c.data[3:])
    cl = await core.get_client(cid)
    if not u or not cl or (u["role"] != "admin" and cl["staff_id"] != u["id"]):
        return await c.answer("Немає доступу", show_alert=True)
    h = await core.q("SELECT * FROM history WHERE client_id=? ORDER BY id DESC LIMIT 8", (cid,))
    t = f"<b>Клієнт #{cid}</b> (додав {E(cl['sname'] or '')})\n" + E(core.card_text({**cl, 'status': await core.status_title(cl['status'])}))
    if cl["note"]:
        t += f"\n📝 {E(cl['note'])}"
    t += "\n\n🕘 Історія:\n" + "\n".join(f"{x['ts'][5:16]} {E(x['text'])}" for x in h)
    copy = f"\n\n📋 Для пошти:\n<code>{E(cl['fio'] or '')}\n{E(cl['phone'] or '')}\n{E(cl['city'] or '')}, {E(cl['branch'] or '')}\n{E(cl['pname'] or '')} {E(cl['color'] or '')}</code>"
    rows = [[("📝 Нотатка", f"nt:{cid}")]]
    if u["role"] == "admin":
        sts = await core.q("SELECT * FROM statuses ORDER BY pos")
        row = []
        for s in sts:
            row.append((s["title"], f"st:{cid}:{s['code']}"))
            if len(row) == 2:
                rows.append(row); row = []
        if row:
            rows.append(row)
    await c.message.answer(t + copy, parse_mode="HTML", reply_markup=ib(rows))
    await c.answer()


@router.callback_query(F.data.startswith("nt:"))
async def note_ask(c: CallbackQuery, state: FSMContext):
    await state.set_state(S.note)
    await state.update_data(cid=int(c.data[3:]))
    await c.message.answer("Напишіть нотатку:")
    await c.answer()


@router.message(S.note, F.text)
async def note_save(m: Message, state: FSMContext):
    cid = (await state.get_data())["cid"]
    await core.hist(cid, f"📝 {m.text}")
    await state.clear()
    await m.answer("✅ Нотатку додано")


@router.callback_query(F.data.startswith("st:"))
async def change_status(c: CallbackQuery, state: FSMContext):
    if not await need_admin(c):
        return await c.answer("Лише адмін", show_alert=True)
    _, cid, code = c.data.split(":")
    st = await core.q("SELECT * FROM statuses WHERE code=?", (code,), one=True)
    if st["kind"] in ("ttn", "fail"):
        await state.set_state(S.status_note)
        await state.update_data(cid=int(cid), code=code)
        await c.message.answer("Введіть номер ТТН:" if st["kind"] == "ttn" else "Вкажіть причину:")
    else:
        await core.set_status(int(cid), code)
        await c.message.answer(f"✅ #{cid} → {st['title']}")
    await c.answer()


@router.message(S.status_note, F.text)
async def status_note(m: Message, state: FSMContext):
    d = await state.get_data()
    await core.set_status(d["cid"], d["code"], note=m.text.strip())
    await state.clear()
    await m.answer("✅ Статус оновлено, співробітника сповіщено")


# ---------- баланс / виплати ----------
@router.message(F.text.in_({"💰 Баланс", "👤 Кабінет"}))
async def cabinet(m: Message):
    u = await me(m)
    if not u:
        return
    c = await core.cabinet(u)
    t = (f"👤 <b>{E(u['name'] or '')}</b> {('🏷 ' + E(u['tags'])) if u['tags'] else ''}\nСтатус: {u['status']} | Ставка: {u['rate'] or 'за товаром'}\n"
         f"У роботі: {c['active']} | Успішних: {c['success']} | Всього: {c['total']}\n🏅 Рейтинг: {c['rank'] or '—'} з {c['team']}\n\n"
         f"⏳ В очікуванні: {c['pending']} грн\n💵 До виплати: {c['due']} грн\n✅ Виплачено: {c['paid']} грн")
    await m.answer(t, parse_mode="HTML", reply_markup=ib([[("💸 Запросити виплату", "pr:req")]]))


@router.callback_query(F.data == "pr:req")
async def pr_req(c: CallbackQuery, state: FSMContext):
    u = await me(c)
    b = await core.balance(u["id"])
    if b["due"] <= 0:
        return await c.answer("Немає коштів до виплати", show_alert=True)
    await state.set_state(S.payout_details)
    await state.update_data(amount=b["due"])
    saved = f"\nЗбережені: {u['details']} — надішліть «+» щоб використати." if u["details"] else ""
    await c.message.answer(f"Сума: {b['due']} грн. Надішліть реквізити (картка/IBAN).{saved}")
    await c.answer()


@router.message(S.payout_details, F.text)
async def pr_details(m: Message, state: FSMContext):
    u = await me(m)
    amount = (await state.get_data())["amount"]
    det = u["details"] if m.text.strip() == "+" and u["details"] else m.text.strip()
    await core.q("UPDATE users SET details=? WHERE id=?", (det, u["id"]), commit=True)
    rid = await core.q("INSERT INTO payout_requests(staff_id,amount,details,ts) VALUES(?,?,?,?)", (u["id"], amount, det, core.now()), commit=True)
    await state.clear()
    await m.answer("✅ Запит на виплату надіслано.")
    await core.notify_admins(f"💸 Запит виплати #{rid}\n{E(u['name'] or '')} @{u['username'] or ''}\nСума: {amount} грн\nРеквізити: <code>{E(det)}</code>",
                             parse_mode="HTML", reply_markup=ib([[("✅ Виплатити", f"pa:ok:{rid}"), ("❌ Відхилити", f"pa:no:{rid}")]]))


@router.callback_query(F.data.startswith("pa:"))
async def pa(c: CallbackQuery, state: FSMContext):
    if not await need_admin(c):
        return await c.answer("Лише адмін", show_alert=True)
    _, act, rid = c.data.split(":")
    r = await core.q("SELECT * FROM payout_requests WHERE id=? AND status='new'", (int(rid),), one=True)
    if not r:
        return await c.answer("Вже оброблено", show_alert=True)
    if act == "no":
        await core.q("UPDATE payout_requests SET status='rejected' WHERE id=?", (r["id"],), commit=True)
        u = await core.q("SELECT * FROM users WHERE id=?", (r["staff_id"],), one=True)
        await core.notify(u["tg_id"], f"❌ Запит виплати #{r['id']} відхилено.")
        return await c.message.edit_text(c.message.text + "\n\n❌ Відхилено")
    await state.set_state(S.payout_done)
    await state.update_data(rid=r["id"])
    await c.message.answer(f"Виплата #{r['id']} на {r['amount']} грн. Надішліть чек (фото) або коментар:")
    await c.answer()


@router.message(S.payout_done)
async def payout_done(m: Message, state: FSMContext):
    rid = (await state.get_data())["rid"]
    r = await core.q("SELECT * FROM payout_requests WHERE id=?", (rid,), one=True)
    u = await core.q("SELECT * FROM users WHERE id=?", (r["staff_id"],), one=True)
    comment = m.caption or m.text or "чек"
    await core.q("UPDATE payout_requests SET status='paid' WHERE id=?", (rid,), commit=True)
    await core.add_ledger(u["id"], -r["amount"], "payout", f"{comment} ({core.now()[:10]})")
    await state.clear()
    await m.answer("✅ Виплату зафіксовано")
    await core.notify(u["tg_id"], f"✅ Виплату {r['amount']} грн проведено. {E(comment)}")
    if m.photo:
        try:
            await m.bot.send_photo(u["tg_id"], m.photo[-1].file_id, caption="Чек")
        except Exception:
            pass


# ---------- промо / шаблони ----------
@router.message(F.text == "📦 Промо")
async def promo(m: Message):
    if not await me(m):
        return
    ps = await core.q("SELECT * FROM products WHERE hidden=0")
    await m.answer("📦 Оберіть товар:", reply_markup=ib([[(f"{p['name']} — {p['price']} грн", f"pm:{p['id']}")] for p in ps]))


@router.callback_query(F.data.startswith("pm:"))
async def promo_card(c: CallbackQuery):
    p = await core.q("SELECT * FROM products WHERE id=?", (int(c.data[3:]),), one=True)
    t = (f"<b>{E(p['name'])}</b> — {p['price']} грн (виплата {p['payout']} грн, залишок {p['stock']})\n{E(p['full'] or p['short'])}\n\n"
         f"📸 Instagram:\n<code>{E(p['ad_ig'])}</code>\n\n🎵 TikTok:\n<code>{E(p['ad_tt'])}</code>\n\n✈️ Telegram:\n<code>{E(p['ad_tg'])}</code>\n\n<code>{E(p['hashtags'])}</code>")
    faq = "\n\n❓ Скрипти:\n" + "\n".join(f"<b>{E(a.split('|')[0])}</b> → {E('|'.join(a.split('|')[1:]))}" for a in p["faq"].split("\n") if "|" in a) if p["faq"] else ""
    await c.message.answer(t + faq, parse_mode="HTML")
    for md in [x for x in p["media"].split(",") if x]:
        kind, _, val = md.partition(":")
        try:
            await (c.message.answer_photo(val) if kind == "photo" else c.message.answer_video(val) if kind == "video" else c.message.answer_document(val))
        except Exception:
            pass
    await c.answer()


@router.message(F.text == "🧰 Шаблони")
async def templates(m: Message):
    if not await me(m):
        return
    ts = await core.q("SELECT * FROM templates")
    await m.answer("🧰 Шаблони повідомлень клієнтам (натисніть, щоб скопіювати):\n\n" + "\n\n".join(f"<b>{E(t['title'])}</b>\n<code>{E(t['body'])}</code>" for t in ts), parse_mode="HTML")


# ---------- адмін ----------
async def admin_menu_kb():
    return ib([[("👥 Команда", "ad:team"), ("📝 Заявки (виплати)", "ad:pay")], [("📊 Сьогодні", "ad:s:1"), ("📊 7 днів", "ad:s:7")],
               [("📊 30 днів", "ad:s:30"), ("📊 Весь час", "ad:s:0")], [("📋 Усі клієнти", "ad:cl"), ("🔎 Нові ліди", "ad:new")],
               [("📤 Експорт CSV", "ad:csv"), ("💾 Бекап", "ad:bk")], [("📦 Товари", "ad:prod"), ("❔ Команди", "ad:help")]])


@router.message(F.text == "🛠 Адмін")
async def admin(m: Message):
    if await need_admin(m):
        await m.answer("🛠 Адмін-панель", reply_markup=await admin_menu_kb())


HELP = """<b>Команди адміна</b>
/add id|@user — додати співробітника
/remove id|@user — видалити (історія лишається)
/freeze, /unfreeze, /ban id|@user
/tag id|@user тег — тег; /group id|@user назва — група
/rate id|@user сума|- — індивідуальна ставка
/bonus id|@user сума [коментар]; /fine id|@user сума [коментар]
/broadcast [група:Назва] текст — розсилка
/addproduct назва|категорія|ціна|виплата|залишок|опис
/setprod id поле значення — поля: name category price payout stock short full ad_ig ad_tt ad_tg hashtags faq
/hide id, /show id, /delproduct id, /setstock id N
/media id — підпис до фото/відео для промо (фото з підписом /media id)
/addstatus code|назва|active|ttn|success|fail
/addtpl назва|текст
/find запит — пошук по клієнтах/ТТН/співробітниках
/setting ключ значення — report_time (HH:MM), default_payout, low_stock, auto_backup
/stats [днів], /export, /backup, /xlsx [днів] — Excel-звіт
/log [N] — журнал дій; /whois id|@user; /team_report
/rule_add назва|метрика|поріг|днів|бонус; /rules; /rule_del id; /rule_run — бонуси за плани
/staffrate id|@user id_товару сума|- — ставка співробітника на товар; /staffrates id|@user
/mass_status код id1,id2; /reassign id_клієнта id|@user; /delclient id
/stale — ліди без руху; /remind_run — нагадування зараз
/tpls, /tpl_del id; CSV-імпорт: надішліть файл з підписом /import
Для всіх: /plan — мій прогрес по планах, /top — топ тижня"""


async def target(m, parts_idx=1):
    parts = m.text.split(maxsplit=parts_idx + 1)
    if len(parts) <= parts_idx:
        await m.answer("Вкажіть ID або @username")
        return None, parts
    u = await core.resolve(parts[parts_idx])
    if not u:
        await m.answer("Не знайдено співробітника")
    return u, parts


@router.message(Command("add"))
async def cmd_add(m: Message):
    if not await need_admin(m):
        return
    arg = m.text.split(maxsplit=1)[1] if len(m.text.split()) > 1 else ""
    if not arg:
        return await m.answer("/add id або @username")
    u = await core.add_staff(arg)
    await core.notify(u["tg_id"], "🎉 Вас додано в команду. Натисніть /start")
    await m.answer(f"✅ Додано: {arg}")


async def set_state_cmd(m, status, text):
    if not await need_admin(m):
        return
    u, _ = await target(m)
    if u:
        await core.q("UPDATE users SET status=? WHERE id=?", (status, u["id"]), commit=True)
        await core.notify(u["tg_id"], text)
        await m.answer(f"✅ {u['name'] or u['username'] or u['tg_id']}: {status}")


@router.message(Command("remove"))
async def c1(m: Message): await set_state_cmd(m, "removed", "Вас видалено з команди.")
@router.message(Command("freeze"))
async def c2(m: Message): await set_state_cmd(m, "frozen", "❄️ Ваш акаунт тимчасово заморожено.")
@router.message(Command("unfreeze"))
async def c3(m: Message): await set_state_cmd(m, "active", "✅ Акаунт розморожено.")
@router.message(Command("ban"))
async def c4(m: Message): await set_state_cmd(m, "banned", "⛔ Вас заблоковано.")


@router.message(Command("tag"))
async def cmd_tag(m: Message):
    if await need_admin(m):
        u, p = await target(m)
        if u and len(p) > 2:
            tags = ",".join(sorted(set([x for x in u["tags"].split(",") if x] + [p[2]])))
            await core.q("UPDATE users SET tags=? WHERE id=?", (tags, u["id"]), commit=True)
            await m.answer("✅ " + tags)


@router.message(Command("group"))
async def cmd_group(m: Message):
    if await need_admin(m):
        u, p = await target(m)
        if u and len(p) > 2:
            await core.q("UPDATE users SET grp=? WHERE id=?", (p[2], u["id"]), commit=True)
            await m.answer("✅ Група: " + p[2])


@router.message(Command("rate"))
async def cmd_rate(m: Message):
    if await need_admin(m):
        u, p = await target(m)
        if u and len(p) > 2:
            await core.q("UPDATE users SET rate=? WHERE id=?", (None if p[2] == "-" else int(p[2]), u["id"]), commit=True)
            await m.answer("✅ Ставку оновлено (діє на нові заявки)")


async def money_cmd(m, sign, kind):
    if await need_admin(m):
        u, p = await target(m)
        if u and len(p) > 2:
            rest = p[2].split(maxsplit=1)
            amt = int(rest[0]) * sign
            com = rest[1] if len(rest) > 1 else ""
            await core.add_ledger(u["id"], amt, kind, com)
            await core.notify(u["tg_id"], f"{'🎁 Бонус' if sign > 0 else '⚠️ Штраф'}: {abs(amt)} грн. {com}")
            await m.answer("✅ Зафіксовано")


@router.message(Command("bonus"))
async def cmd_bonus(m: Message): await money_cmd(m, 1, "bonus")
@router.message(Command("fine"))
async def cmd_fine(m: Message): await money_cmd(m, -1, "penalty")


@router.message(Command("broadcast"))
async def cmd_bc(m: Message):
    if not await need_admin(m):
        return
    text = m.text.partition(" ")[2].strip()
    grp = None
    if text.startswith("група:"):
        grp, _, text = text[6:].partition(" ")
    us = await core.q("SELECT * FROM users WHERE status='active' AND tg_id IS NOT NULL" + (" AND grp=?" if grp else ""), (grp,) if grp else ())
    for u in us:
        await core.notify(u["tg_id"], "📢 " + text)
    await m.answer(f"✅ Надіслано: {len(us)}")


@router.message(Command("addproduct"))
async def cmd_addp(m: Message):
    if not await need_admin(m):
        return
    f = [x.strip() for x in m.text.partition(" ")[2].split("|")]
    if len(f) < 5:
        return await m.answer("/addproduct назва|категорія|ціна|виплата|залишок|опис")
    pid = await core.q("INSERT INTO products(name,category,price,payout,stock,short) VALUES(?,?,?,?,?,?)", (f[0], f[1], int(f[2]), int(f[3]), int(f[4]), f[5] if len(f) > 5 else ""), commit=True)
    await m.answer(f"✅ Товар #{pid} додано. Додайте рекламні тексти: /setprod {pid} ad_ig текст")


@router.message(Command("setprod"))
async def cmd_setprod(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split(maxsplit=3)
    ok = {"name", "category", "price", "payout", "stock", "short", "full", "ad_ig", "ad_tt", "ad_tg", "hashtags", "faq", "media"}
    if len(p) < 4 or p[2] not in ok:
        return await m.answer("/setprod id поле значення")
    await core.q(f"UPDATE products SET {p[2]}=? WHERE id=?", (p[3], int(p[1])), commit=True)
    await m.answer("✅ Оновлено")


@router.message(Command("hide", "show", "delproduct", "setstock"))
async def cmd_prod(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    cmd, pid = p[0][1:].split("@")[0], int(p[1])
    if cmd == "hide": await core.q("UPDATE products SET hidden=1 WHERE id=?", (pid,), commit=True)
    elif cmd == "show": await core.q("UPDATE products SET hidden=0 WHERE id=?", (pid,), commit=True)
    elif cmd == "delproduct": await core.q("DELETE FROM products WHERE id=?", (pid,), commit=True)
    else:
        await core.q("UPDATE products SET stock=? WHERE id=?", (int(p[2]), pid), commit=True)
        await core.low_stock(pid)
    await m.answer("✅ Готово")


@router.message(Command("media"))
async def cmd_media(m: Message):
    if await need_admin(m):
        await m.answer("Надішліть фото з підписом /media ID, або відео/файл з підписом /media ID")


@router.message(F.video | F.document, F.caption.startswith("/media"))
async def media_file(m: Message):
    if not await need_admin(m):
        return
    pid = int(m.caption.split()[1])
    kind, fid = ("video", m.video.file_id) if m.video else ("doc", m.document.file_id)
    p = await core.q("SELECT media FROM products WHERE id=?", (pid,), one=True)
    await core.q("UPDATE products SET media=? WHERE id=?", ((p["media"] + "," if p["media"] else "") + f"{kind}:{fid}", pid), commit=True)
    await m.answer("✅ Додано до промо")


@router.message(Command("addstatus"))
async def cmd_addstatus(m: Message):
    if await need_admin(m):
        f = [x.strip() for x in m.text.partition(" ")[2].split("|")]
        n = (await core.q("SELECT COUNT(*) n FROM statuses", one=True))["n"]
        await core.q("INSERT OR REPLACE INTO statuses VALUES(?,?,?,?)", (f[0], f[1], f[2] if len(f) > 2 else "active", n), commit=True)
        await m.answer("✅ Статус збережено")


@router.message(Command("addtpl"))
async def cmd_addtpl(m: Message):
    if await need_admin(m):
        t, _, b = m.text.partition(" ")[2].partition("|")
        await core.q("INSERT INTO templates(title,body) VALUES(?,?)", (t.strip(), b.strip()), commit=True)
        await m.answer("✅ Шаблон додано")


@router.message(Command("setting"))
async def cmd_setting(m: Message):
    if await need_admin(m):
        p = m.text.split(maxsplit=2)
        if len(p) < 3:
            return await m.answer("/setting ключ значення")
        await core.setting(p[1], p[2])
        await m.answer("✅ Збережено")


@router.message(Command("find"))
async def cmd_find(m: Message):
    u = await me(m)
    if not u:
        return
    s = f"%{m.text.partition(' ')[2].strip().lstrip('@')}%"
    cl = await core.q("""SELECT c.*,st.title st FROM clients c LEFT JOIN statuses st ON st.code=c.status LEFT JOIN products p ON p.id=c.product_id
        WHERE (c.username LIKE ? OR c.phone LIKE ? OR c.fio LIKE ? OR c.ttn LIKE ? OR p.name LIKE ?)""" + ("" if u["role"] == "admin" else " AND c.staff_id=%d" % u["id"]) + " LIMIT 15", (s,) * 5)
    await m.answer(f"Знайдено клієнтів: {len(cl)}", reply_markup=list_kb(cl) if cl else None)
    if u["role"] == "admin":
        us = await core.q("SELECT * FROM users WHERE name LIKE ? OR username LIKE ?", (s, s))
        if us:
            await m.answer("👥 " + "\n".join(f"{x['name']} @{x['username']} ({x['tg_id']}) {x['status']}" for x in us))


@router.message(Command("stats"))
async def cmd_stats(m: Message):
    if await need_admin(m):
        p = m.text.split()
        d = int(p[1]) if len(p) > 1 else 7
        await m.answer(core.stats_text(await core.stats(d), f"За {d} дн." if d else "За весь час"))


@router.message(Command("export"))
async def cmd_export(m: Message):
    if await need_admin(m):
        await m.answer_document(BufferedInputFile(await core.export_csv(), "clients.csv"))


@router.message(Command("backup"))
async def cmd_backup(m: Message):
    if await need_admin(m):
        await m.answer_document(FSInputFile(core.backup()), caption="💾 Бекап бази")


@router.callback_query(F.data.startswith("ad:"))
async def admin_cb(c: CallbackQuery):
    if not await need_admin(c):
        return await c.answer("Лише адмін", show_alert=True)
    a = c.data.split(":")
    msg = c.message
    if a[1] == "s":
        d = int(a[2])
        await msg.answer(core.stats_text(await core.stats(d), f"За {d} дн." if d else "За весь час"))
    elif a[1] == "team":
        us = await core.q("SELECT * FROM users ORDER BY id")
        rows = []
        for u in us:
            b = await core.balance(u["id"])
            rows.append(f"{'👑' if u['role'] == 'admin' else '👤'} {u['name'] or ''} @{u['username'] or '—'} [{u['tg_id']}] {u['status']} {u['tags']} {u['grp']} | до виплати {b['due']}")
        await msg.answer("👥 Команда:\n" + "\n".join(rows))
    elif a[1] == "pay":
        rs = await core.q("SELECT r.*,u.name FROM payout_requests r JOIN users u ON u.id=r.staff_id WHERE r.status='new'")
        if not rs:
            await msg.answer("Запитів на виплату немає")
        for r in rs:
            await msg.answer(f"💸 #{r['id']} {r['name']} — {r['amount']} грн\n{r['details']}", reply_markup=ib([[("✅ Виплатити", f"pa:ok:{r['id']}"), ("❌", f"pa:no:{r['id']}")]]))
    elif a[1] in ("cl", "new"):
        rows = await client_list(None, 20, "new" if a[1] == "new" else None)
        await msg.answer("Клієнти:" if rows else "Порожньо", reply_markup=list_kb(rows) if rows else None)
    elif a[1] == "csv":
        await msg.answer_document(BufferedInputFile(await core.export_csv(), "clients.csv"))
    elif a[1] == "bk":
        await msg.answer_document(FSInputFile(core.backup()), caption="💾 Бекап бази")
    elif a[1] == "prod":
        ps = await core.q("SELECT * FROM products")
        await msg.answer("📦 Товари:\n" + "\n".join(f"#{p['id']} {p['name']} | {p['price']}/{p['payout']} грн | залишок {p['stock']} {'🙈' if p['hidden'] else ''}" for p in ps))
    elif a[1] == "help":
        await msg.answer(HELP, parse_mode="HTML")
    await c.answer()


# ---------- вільний текст = швидка передача клієнта ----------
@router.message(F.text & ~F.text.startswith("/"))
async def free_text(m: Message, state: FSMContext):
    u = await me(m)
    if not u:
        return await m.answer("Натисніть /start")
    if not await quick_capture(m, state, m.text, (await state.get_data()).get("files", [])):
        await m.answer("Не знайшов @username чи телефон. Натисніть «➕ Новий клієнт» або надішліть дані повністю.")

==================================================================
ФАЙЛ: app/admin_extra.py
==================================================================
"""Додаткові команди: правила бонусів, аудит, індивідуальні ставки, імпорт CSV,
масова зміна статусів, передача клієнтів, топ і план співробітників."""
import csv
import html
import io

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from . import bonus_rules, core, reminders, xlsx_export
from .bot import me, need_admin, ADMIN_IDS

router = Router()
E = html.escape


# ---------- аудит ----------
@router.message(Command("log"))
async def cmd_log(m: Message):
    if not await need_admin(m):
        return
    parts = m.text.split()
    n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 20
    rows = await core.q("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(n, 60),))
    if not rows:
        return await m.answer("Журнал порожній.")
    text = "\n".join(f"{r['ts'][5:16]} [{r['actor']}] {r['action']}: {r['detail']}" for r in rows)
    await m.answer("<pre>" + E(text[:3800]) + "</pre>", parse_mode="HTML")


# ---------- бонус-правила ----------
@router.message(Command("rule_add"))
async def cmd_rule_add(m: Message):
    """/rule_add назва|метрика(success|clients)|поріг|днів|бонус"""
    if not await need_admin(m):
        return
    f = [x.strip() for x in m.text.partition(" ")[2].split("|")]
    if len(f) != 5:
        return await m.answer(
            "Формат: /rule_add назва|метрика|поріг|днів|бонус\n"
            "Метрики: success (забрано), clients (передано)\n"
            "Приклад: /rule_add 5 клієнтів за тиждень|success|5|7|200"
        )
    try:
        rid = await bonus_rules.add_rule(f[0], f[1], int(f[2]), int(f[3]), int(f[4]))
    except ValueError as e:
        return await m.answer(f"⚠️ {e}")
    await m.answer(f"✅ Правило #{rid} створено.")


@router.message(Command("rules"))
async def cmd_rules(m: Message):
    u = await me(m)
    if not u:
        return
    rules = await bonus_rules.list_rules(only_active=False)
    if not rules:
        return await m.answer("Правил ще немає. Додайте: /rule_add")
    lines = [
        f"#{r['id']} {r['title']} — {r['threshold']} {bonus_rules.METRICS[r['metric']]} за {r['days']} дн. → +{r['bonus']} грн"
        + ("" if r["active"] else " (вимкнено)")
        for r in rules
    ]
    await m.answer("🎯 Правила бонусів:\n" + "\n".join(lines))


@router.message(Command("rule_del"))
async def cmd_rule_del(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 2 or not p[1].isdigit():
        return await m.answer("/rule_del id")
    await bonus_rules.delete_rule(int(p[1]))
    await m.answer("✅ Видалено")


@router.message(Command("rule_run"))
async def cmd_rule_run(m: Message):
    if await need_admin(m):
        awards = await bonus_rules.evaluate()
        await m.answer(f"Перевірено правила. Видано бонусів: {len(awards)}")


@router.message(Command("plan"))
async def cmd_plan(m: Message):
    u = await me(m)
    if not u:
        return
    await m.answer("🎯 Ваш прогрес:\n\n" + bonus_rules.format_progress(await bonus_rules.progress(u["id"])))


@router.message(Command("top"))
async def cmd_top(m: Message):
    if not await me(m):
        return
    s = await core.stats(7)
    if not s["top_staff"]:
        return await m.answer("За 7 днів ще немає продажів.")
    medals = ["🥇", "🥈", "🥉"]
    lines = [
        f"{medals[i] if i < 3 else str(i + 1) + '.'} {r['name'] or '@' + (r['username'] or '')} — {r['n']}"
        for i, r in enumerate(s["top_staff"])
    ]
    await m.answer("🏆 Топ тижня:\n" + "\n".join(lines))


# ---------- індивідуальні ставки на товар ----------
@router.message(Command("staffrate"))
async def cmd_staffrate(m: Message):
    """/staffrate id|@user id_товару сума|-"""
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 4:
        return await m.answer("/staffrate id|@user id_товару сума|-")
    u = await core.resolve(p[1])
    if not u:
        return await m.answer("Співробітника не знайдено")
    pid = int(p[2])
    if p[3] == "-":
        await core.q("DELETE FROM staff_rates WHERE staff_id=? AND product_id=?", (u["id"], pid), commit=True)
    else:
        await core.q(
            "INSERT OR REPLACE INTO staff_rates VALUES(?,?,?)", (u["id"], pid, int(p[3])), commit=True
        )
    await core.audit("admin", "staffrate", f"{u['id']} product={pid} rate={p[3]}")
    await m.answer("✅ Ставку збережено (діє на нові заявки)")


@router.message(Command("staffrates"))
async def cmd_staffrates(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 2:
        return await m.answer("/staffrates id|@user")
    u = await core.resolve(p[1])
    if not u:
        return await m.answer("Співробітника не знайдено")
    rows = await core.q(
        "SELECT sr.rate,pr.name FROM staff_rates sr JOIN products pr ON pr.id=sr.product_id WHERE sr.staff_id=?",
        (u["id"],),
    )
    base = u["rate"] or "за товаром"
    await m.answer(
        f"Ставки {u['name'] or u['username']}: загальна {base}\n"
        + ("\n".join(f"• {r['name']}: {r['rate']} грн" for r in rows) or "Індивідуальних по товарах немає")
    )


# ---------- клієнти: масові дії ----------
@router.message(Command("mass_status"))
async def cmd_mass_status(m: Message):
    """/mass_status код 12,15,18"""
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 3:
        return await m.answer("/mass_status код id1,id2,id3")
    ok = bad = 0
    for raw in p[2].split(","):
        if raw.strip().isdigit() and await core.set_status(int(raw), p[1], by="масово"):
            ok += 1
        else:
            bad += 1
    await m.answer(f"✅ Оновлено: {ok}, не вдалося: {bad}")


@router.message(Command("reassign"))
async def cmd_reassign(m: Message):
    """/reassign id_клієнта id|@співробітник"""
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 3:
        return await m.answer("/reassign id_клієнта id|@співробітник")
    u = await core.resolve(p[2])
    c = await core.get_client(int(p[1]))
    if not u or not c:
        return await m.answer("Клієнта або співробітника не знайдено")
    await core.q("UPDATE clients SET staff_id=? WHERE id=?", (u["id"], c["id"]), commit=True)
    await core.hist(c["id"], f"Передано співробітнику {u['name'] or u['username']}")
    await core.audit("admin", "reassign", f"#{c['id']} → {u['id']}")
    await core.notify(u["tg_id"], f"📥 Вам передано клієнта #{c['id']}")
    await m.answer("✅ Передано")


@router.message(Command("delclient"))
async def cmd_delclient(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 2 or not p[1].isdigit():
        return await m.answer("/delclient id")
    await core.set_status(int(p[1]), "cancel", by="адмін", note="видалено адміном")
    await m.answer("✅ Клієнта переведено в «Скасовано» (історія збережена)")


@router.message(Command("stale"))
async def cmd_stale(m: Message):
    if await need_admin(m):
        stale, _ = await reminders.stale_leads()
        if not stale:
            return await m.answer("Усі ліди в русі 👍")
        await m.answer(
            f"⏰ Без руху понад 24 год: {len(stale)}\n"
            + "\n".join(f"#{c['id']} {c['fio'] or c['username'] or c['phone']} — {c['sname'] or ''}" for c in stale[:30])
        )


@router.message(Command("remind_run"))
async def cmd_remind_run(m: Message):
    if await need_admin(m):
        r = await reminders.run_all()
        await m.answer(f"Нагадувань: посилки {r['parcels']}, ліди {r['stale']}")


@router.message(Command("tpl_del"))
async def cmd_tpl_del(m: Message):
    if await need_admin(m):
        p = m.text.split()
        if len(p) > 1 and p[1].isdigit():
            await core.q("DELETE FROM templates WHERE id=?", (int(p[1]),), commit=True)
            await m.answer("✅ Видалено")


@router.message(Command("tpls"))
async def cmd_tpls(m: Message):
    if await need_admin(m):
        ts = await core.q("SELECT * FROM templates")
        await m.answer("\n".join(f"#{t['id']} {t['title']}" for t in ts) or "Порожньо")


# ---------- Excel / імпорт ----------
@router.message(Command("xlsx"))
async def cmd_xlsx(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    days = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
    data = await xlsx_export.build(days)
    await m.answer_document(BufferedInputFile(data, "rkify_report.xlsx"), caption="📊 Excel-звіт")


@router.message(F.document, F.caption.startswith("/import"))
async def import_csv(m: Message):
    """CSV з колонками: fio,phone,username,city,branch,product,color,staff"""
    admin = await need_admin(m)
    if not admin:
        return
    buf = io.BytesIO()
    await m.bot.download(m.document, destination=buf)
    text = buf.getvalue().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    prods = await core.q("SELECT * FROM products")
    added = skipped = 0
    for row in reader:
        d = {k: (row.get(k) or "").strip() for k in ("fio", "phone", "username", "city", "branch", "color")}
        d["username"] = d["username"].lstrip("@").lower()
        if d["phone"]:
            d["phone"] = core.normphone(d["phone"])
        if not d["phone"] and not d["username"]:
            skipped += 1
            continue
        name = (row.get("product") or "").strip().lower()
        prod = next((p for p in prods if name and name in p["name"].lower()), None)
        d["product_id"] = prod["id"] if prod else None
        who = (row.get("staff") or "").strip()
        owner = await core.resolve(who) if who else admin
        await core.create_client(owner or admin, d, notify=False)
        added += 1
    await core.audit(admin["tg_id"], "import", f"added={added} skipped={skipped}")
    await m.answer(f"📥 Імпорт завершено: додано {added}, пропущено {skipped}")


@router.message(Command("team_report"))
async def cmd_team_report(m: Message):
    if not await need_admin(m):
        return
    lines = []
    for u in await core.q("SELECT * FROM users WHERE status='active' AND role!='admin'"):
        c = await core.cabinet(u)
        lines.append(
            f"{u['name'] or '@' + (u['username'] or '')}: у роботі {c['active']}, успішних {c['success']}, "
            f"до виплати {c['due']} грн"
        )
    await m.answer("👥 Звіт по команді:\n" + ("\n".join(lines) or "Співробітників немає"))


@router.message(Command("whois"))
async def cmd_whois(m: Message):
    if not await need_admin(m):
        return
    p = m.text.split()
    if len(p) < 2:
        return await m.answer("/whois id|@user")
    u = await core.resolve(p[1])
    if not u:
        return await m.answer("Не знайдено")
    c = await core.cabinet(u)
    await m.answer(
        f"{u['name']} @{u['username']} [{u['tg_id']}] {u['role']}/{u['status']}\n"
        f"Теги: {u['tags'] or '—'} · Група: {u['grp'] or '—'} · Ставка: {u['rate'] or '—'}\n"
        f"У роботі {c['active']} · успішних {c['success']} · рейтинг {c['rank'] or '—'}/{c['team']}\n"
        f"Очікує {c['pending']} · До виплати {c['due']} · Виплачено {c['paid']}"
    )

==================================================================
ФАЙЛ: app/api.py
==================================================================
import os, hmac, hashlib, json, time
from urllib.parse import parse_qsl
from fastapi import APIRouter, Header, HTTPException, Depends
from pydantic import BaseModel
from . import core

router = APIRouter(prefix="/api")
TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x]


def verify(init: str):
    try:
        data = dict(parse_qsl(init, keep_blank_values=True))
        h = data.pop("hash")
        s = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(hmac.new(key, s.encode(), hashlib.sha256).hexdigest(), h):
            raise ValueError
        if time.time() - int(data.get("auth_date", 0)) > 7 * 86400:
            raise ValueError("expired")
        return json.loads(data["user"])
    except Exception:
        raise HTTPException(401, "bad initData")


async def user(x_init_data: str = Header("")):
    tg = verify(x_init_data)
    u = await core.q("SELECT * FROM users WHERE tg_id=?", (tg["id"],), one=True)
    if not u and tg["id"] in ADMIN_IDS:
        class T: id = tg["id"]; username = tg.get("username"); first_name = tg.get("first_name"); last_name = tg.get("last_name")
        u = await core.start_user(T, ADMIN_IDS)
    if not u or u["status"] != "active":
        raise HTTPException(403, "no access")
    return u


async def admin(u=Depends(user)):
    if u["role"] != "admin":
        raise HTTPException(403, "admin only")
    return u


@router.get("/me")
async def me(u=Depends(user)):
    return {"user": u, "cabinet": await core.cabinet(u), "statuses": await core.q("SELECT * FROM statuses ORDER BY pos")}


@router.get("/products")
async def products(u=Depends(user)):
    return await core.q("SELECT * FROM products" + ("" if u["role"] == "admin" else " WHERE hidden=0"))


@router.get("/templates")
async def templates(u=Depends(user)):
    return await core.q("SELECT * FROM templates")


class Parse(BaseModel):
    text: str


@router.post("/parse")
async def parse(b: Parse, u=Depends(user)):
    d = core.parse_text(b.text)
    p = await core.match_product(d, b.text)
    if p:
        d["product_id"] = p["id"]
    d["dupes"] = await core.find_dupes(d.get("username"), d.get("phone"))
    return d


class ClientIn(BaseModel):
    fio: str = ""
    phone: str = ""
    username: str = ""
    city: str = ""
    branch: str = ""
    product_id: int | None = None
    color: str = ""


@router.post("/clients")
async def add_client(b: ClientIn, u=Depends(user)):
    d = b.model_dump()
    d["username"] = d["username"].lstrip("@").lower()
    d["phone"] = core.normphone(d["phone"]) if d["phone"] else ""
    return {"id": await core.create_client(u, d)}


@router.get("/clients")
async def clients(u=Depends(user), all: int = 0, q: str = ""):
    sql = """SELECT c.*,s.title st_title,p.name pname,u.name sname FROM clients c LEFT JOIN statuses s ON s.code=c.status
      LEFT JOIN products p ON p.id=c.product_id LEFT JOIN users u ON u.id=c.staff_id WHERE 1=1"""
    args = []
    if u["role"] != "admin" or not all:
        sql += " AND c.staff_id=?"; args.append(u["id"])
    if q:
        sql += " AND (c.fio LIKE ? OR c.username LIKE ? OR c.phone LIKE ? OR c.ttn LIKE ?)"; args += [f"%{q}%"] * 4
    return await core.q(sql + " ORDER BY c.id DESC LIMIT 100", tuple(args))


@router.get("/clients/{cid}")
async def client(cid: int, u=Depends(user)):
    c = await core.get_client(cid)
    if not c or (u["role"] != "admin" and c["staff_id"] != u["id"]):
        raise HTTPException(404)
    return {**c, "history": await core.q("SELECT * FROM history WHERE client_id=? ORDER BY id DESC", (cid,))}


class StatusIn(BaseModel):
    code: str
    note: str = ""


@router.post("/clients/{cid}/status")
async def status(cid: int, b: StatusIn, u=Depends(admin)):
    if not await core.set_status(cid, b.code, note=b.note):
        raise HTTPException(404)
    return {"ok": True}


class PayIn(BaseModel):
    details: str


@router.post("/payout/request")
async def payout_request(b: PayIn, u=Depends(user)):
    bal = await core.balance(u["id"])
    if bal["due"] <= 0:
        raise HTTPException(400, "Немає коштів до виплати")
    await core.q("UPDATE users SET details=? WHERE id=?", (b.details, u["id"]), commit=True)
    rid = await core.q("INSERT INTO payout_requests(staff_id,amount,details,ts) VALUES(?,?,?,?)", (u["id"], bal["due"], b.details, core.now()), commit=True)
    await core.notify_admins(f"💸 Запит виплати #{rid}: {u['name']} — {bal['due']} грн\n{b.details}")
    return {"ok": True}


@router.get("/admin/team")
async def team(u=Depends(admin)):
    us = await core.q("SELECT * FROM users ORDER BY id")
    for x in us:
        x["balance"] = await core.balance(x["id"])
    return us


class UserAct(BaseModel):
    ident: str = ""
    action: str
    value: str = ""


@router.post("/admin/user")
async def user_act(b: UserAct, u=Depends(admin)):
    if b.action == "add":
        t = await core.add_staff(b.ident)
        await core.notify(t["tg_id"], "🎉 Вас додано в команду. Натисніть /start")
        return {"ok": True}
    t = await core.resolve(b.ident)
    if not t:
        raise HTTPException(404, "not found")
    if b.action in ("active", "frozen", "banned", "removed", "pending"):
        await core.q("UPDATE users SET status=? WHERE id=?", (b.action, t["id"]), commit=True)
        if b.action == "active" and t["status"] == "pending":
            await core.notify(t["tg_id"], "🎉 Вас прийнято в команду! Натисніть /start")
    elif b.action == "tag":
        await core.q("UPDATE users SET tags=? WHERE id=?", (b.value, t["id"]), commit=True)
    elif b.action == "group":
        await core.q("UPDATE users SET grp=? WHERE id=?", (b.value, t["id"]), commit=True)
    elif b.action == "rate":
        await core.q("UPDATE users SET rate=? WHERE id=?", (int(b.value) if b.value else None, t["id"]), commit=True)
    elif b.action in ("bonus", "fine"):
        amt = int(b.value) * (1 if b.action == "bonus" else -1)
        await core.add_ledger(t["id"], amt, "bonus" if amt > 0 else "penalty", "з Mini App")
        await core.notify(t["tg_id"], f"{'🎁 Бонус' if amt > 0 else '⚠️ Штраф'}: {abs(amt)} грн")
    return {"ok": True}


@router.get("/admin/stats")
async def stats(days: int = 7, u=Depends(admin)):
    return await core.stats(days)


@router.get("/admin/payouts")
async def payouts(u=Depends(admin)):
    return await core.q("SELECT r.*,u.name,u.username FROM payout_requests r JOIN users u ON u.id=r.staff_id ORDER BY r.id DESC LIMIT 50")


class PayDone(BaseModel):
    approve: bool = True
    comment: str = ""


@router.post("/admin/payouts/{rid}")
async def payout_done(rid: int, b: PayDone, u=Depends(admin)):
    r = await core.q("SELECT * FROM payout_requests WHERE id=? AND status='new'", (rid,), one=True)
    if not r:
        raise HTTPException(404)
    t = await core.q("SELECT * FROM users WHERE id=?", (r["staff_id"],), one=True)
    if b.approve:
        await core.q("UPDATE payout_requests SET status='paid' WHERE id=?", (rid,), commit=True)
        await core.add_ledger(t["id"], -r["amount"], "payout", f"{b.comment} ({core.now()[:10]})")
        await core.notify(t["tg_id"], f"✅ Виплату {r['amount']} грн проведено. {b.comment}")
    else:
        await core.q("UPDATE payout_requests SET status='rejected' WHERE id=?", (rid,), commit=True)
        await core.notify(t["tg_id"], f"❌ Запит виплати #{rid} відхилено. {b.comment}")
    return {"ok": True}


class ProductIn(BaseModel):
    id: int | None = None
    name: str
    category: str = ""
    price: int = 0
    payout: int = 0
    stock: int = 0
    short: str = ""
    full: str = ""
    ad_ig: str = ""
    ad_tt: str = ""
    ad_tg: str = ""
    hashtags: str = ""
    faq: str = ""
    hidden: int = 0


@router.post("/admin/product")
async def product_save(b: ProductIn, u=Depends(admin)):
    d = b.model_dump()
    pid = d.pop("id")
    if pid:
        await core.q("UPDATE products SET " + ",".join(f"{k}=?" for k in d) + " WHERE id=?", tuple(d.values()) + (pid,), commit=True)
    else:
        await core.q("INSERT INTO products(" + ",".join(d) + ") VALUES(" + ",".join("?" * len(d)) + ")", tuple(d.values()), commit=True)
    return {"ok": True}


@router.delete("/admin/product/{pid}")
async def product_del(pid: int, u=Depends(admin)):
    await core.q("DELETE FROM products WHERE id=?", (pid,), commit=True)
    return {"ok": True}

==================================================================
ФАЙЛ: app/api_extra.py
==================================================================
"""Додаткові API для Mini App: плани, аудит, шаблони, розсилка, налаштування."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from aiogram.types import BufferedInputFile

from . import bonus_rules, core, reminders, xlsx_export
from .api import admin, user

router = APIRouter(prefix="/api/x")

SETTING_KEYS = ["default_payout", "report_time", "low_stock", "auto_backup", "remind_days"]


@router.get("/progress")
async def progress(u=Depends(user)):
    items = await bonus_rules.progress(u["id"])
    return [
        {
            "title": i["rule"]["title"],
            "have": i["have"],
            "need": i["need"],
            "bonus": i["rule"]["bonus"],
            "awarded": i["awarded"],
            "ends": i["ends"],
        }
        for i in items
    ]


@router.get("/leaderboard")
async def leaderboard(days: int = 7, u=Depends(user)):
    s = await core.stats(days)
    return s["top_staff"]


class RuleIn(BaseModel):
    title: str
    metric: str = "success"
    threshold: int
    days: int = 7
    bonus: int


@router.get("/rules")
async def rules(u=Depends(admin)):
    return await bonus_rules.list_rules(only_active=False)


@router.post("/rules")
async def rule_add(b: RuleIn, u=Depends(admin)):
    try:
        rid = await bonus_rules.add_rule(b.title, b.metric, b.threshold, b.days, b.bonus)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": rid}


@router.delete("/rules/{rid}")
async def rule_del(rid: int, u=Depends(admin)):
    await bonus_rules.delete_rule(rid)
    return {"ok": True}


@router.get("/audit")
async def audit(limit: int = 50, u=Depends(admin)):
    return await core.q("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(limit, 200),))


class TplIn(BaseModel):
    title: str
    body: str


@router.post("/templates")
async def tpl_add(b: TplIn, u=Depends(admin)):
    await core.q("INSERT INTO templates(title,body) VALUES(?,?)", (b.title, b.body), commit=True)
    return {"ok": True}


@router.delete("/templates/{tid}")
async def tpl_del(tid: int, u=Depends(admin)):
    await core.q("DELETE FROM templates WHERE id=?", (tid,), commit=True)
    return {"ok": True}


class BroadcastIn(BaseModel):
    text: str
    group: str = ""


@router.post("/broadcast")
async def broadcast(b: BroadcastIn, u=Depends(admin)):
    sql = "SELECT * FROM users WHERE status='active' AND tg_id IS NOT NULL"
    args = ()
    if b.group:
        sql += " AND grp=?"
        args = (b.group,)
    users = await core.q(sql, args)
    for t in users:
        await core.notify(t["tg_id"], "📢 " + b.text)
    await core.audit(u["tg_id"], "broadcast", f"group={b.group or 'all'} n={len(users)}")
    return {"sent": len(users)}


@router.get("/settings")
async def settings_get(u=Depends(admin)):
    return {k: await core.setting(k) for k in SETTING_KEYS}


class SettingIn(BaseModel):
    key: str
    value: str


@router.post("/settings")
async def settings_set(b: SettingIn, u=Depends(admin)):
    if b.key not in SETTING_KEYS:
        raise HTTPException(400, "unknown key")
    await core.setting(b.key, b.value)
    await core.audit(u["tg_id"], "setting", f"{b.key}={b.value}")
    return {"ok": True}


class StaffRateIn(BaseModel):
    staff_id: int
    product_id: int
    rate: int | None = None


@router.get("/staffrates/{staff_id}")
async def staffrates(staff_id: int, u=Depends(admin)):
    return await core.q("SELECT * FROM staff_rates WHERE staff_id=?", (staff_id,))


@router.post("/staffrates")
async def staffrate_set(b: StaffRateIn, u=Depends(admin)):
    if b.rate is None:
        await core.q("DELETE FROM staff_rates WHERE staff_id=? AND product_id=?", (b.staff_id, b.product_id), commit=True)
    else:
        await core.q("INSERT OR REPLACE INTO staff_rates VALUES(?,?,?)", (b.staff_id, b.product_id, b.rate), commit=True)
    return {"ok": True}


@router.post("/send-xlsx")
async def send_xlsx(days: int = 0, u=Depends(admin)):
    """Mini App не вміє качати файли напряму — шлемо звіт у чат адміну."""
    data = await xlsx_export.build(days)
    await core.BOT.send_document(u["tg_id"], BufferedInputFile(data, "rkify_report.xlsx"), caption="📊 Excel-звіт")
    return {"ok": True}


@router.post("/remind-run")
async def remind_run(u=Depends(admin)):
    return await reminders.run_all()

==================================================================
ФАЙЛ: app/bonus_rules.py
==================================================================
"""Бонус-правила: «+200 грн за 5 успішних за 7 днів» тощо.

Період рахується «кошиками» по `days` днів від ordinal дати, тому бонус за
один кошик видається кожному співробітнику не більше одного разу.
"""
from datetime import date, datetime

from . import core

METRICS = {
    "success": "успішних (забрано)",
    "clients": "переданих клієнтів",
}


def bucket_of(days, today=None):
    today = today or date.today()
    return today.toordinal() // days


def bucket_start(days, bucket):
    return date.fromordinal(bucket * days).strftime("%Y-%m-%d 00:00:00")


async def add_rule(title, metric, threshold, days, bonus):
    if metric not in METRICS:
        raise ValueError("metric must be one of: " + ", ".join(METRICS))
    if threshold <= 0 or days <= 0 or bonus <= 0:
        raise ValueError("threshold, days and bonus must be positive")
    rid = await core.q(
        "INSERT INTO rules(title,metric,threshold,days,bonus) VALUES(?,?,?,?,?)",
        (title, metric, threshold, days, bonus),
        commit=True,
    )
    await core.audit("admin", "rule_add", f"#{rid} {title} {metric}>={threshold}/{days}д +{bonus}")
    return rid


async def list_rules(only_active=True):
    sql = "SELECT * FROM rules" + (" WHERE active=1" if only_active else "") + " ORDER BY id"
    return await core.q(sql)


async def delete_rule(rid):
    await core.q("DELETE FROM rules WHERE id=?", (rid,), commit=True)
    await core.audit("admin", "rule_del", f"#{rid}")


async def count_metric(staff_id, metric, since):
    if metric == "success":
        row = await core.q(
            "SELECT COALESCE(SUM(CASE WHEN kind='accrual' THEN 1 WHEN kind='reversal' THEN -1 ELSE 0 END),0) n "
            "FROM ledger WHERE staff_id=? AND ts>=? AND kind IN('accrual','reversal')",
            (staff_id, since),
            one=True,
        )
    else:
        row = await core.q(
            "SELECT COUNT(*) n FROM clients WHERE staff_id=? AND created>=?",
            (staff_id, since),
            one=True,
        )
    return max(row["n"], 0)


async def progress(staff_id, today=None):
    """Поточний прогрес співробітника по всіх активних правилах."""
    out = []
    for r in await list_rules():
        b = bucket_of(r["days"], today)
        since = bucket_start(r["days"], b)
        have = await count_metric(staff_id, r["metric"], since)
        awarded = await core.q(
            "SELECT 1 FROM rule_awards WHERE rule_id=? AND staff_id=? AND bucket=?",
            (r["id"], staff_id, b),
            one=True,
        )
        end = date.fromordinal((b + 1) * r["days"] - 1)
        out.append(
            {
                "rule": r,
                "have": have,
                "need": r["threshold"],
                "awarded": bool(awarded),
                "ends": end.strftime("%Y-%m-%d"),
            }
        )
    return out


async def evaluate(today=None):
    """Видає бонуси всім, хто виконав план. Повертає список видач."""
    awards = []
    staff = await core.q("SELECT * FROM users WHERE status='active' AND role!='admin'")
    for r in await list_rules():
        b = bucket_of(r["days"], today)
        since = bucket_start(r["days"], b)
        for u in staff:
            if await core.q(
                "SELECT 1 FROM rule_awards WHERE rule_id=? AND staff_id=? AND bucket=?",
                (r["id"], u["id"], b),
                one=True,
            ):
                continue
            have = await count_metric(u["id"], r["metric"], since)
            if have < r["threshold"]:
                continue
            await core.q(
                "INSERT INTO rule_awards VALUES(?,?,?,?)", (r["id"], u["id"], b, core.now()), commit=True
            )
            await core.add_ledger(u["id"], r["bonus"], "bonus", f"План: {r['title']}")
            await core.notify(
                u["tg_id"],
                f"🎯 План виконано: «{r['title']}»! Бонус +{r['bonus']} грн нараховано.",
            )
            awards.append((u["id"], r["id"], r["bonus"]))
    if awards:
        await core.notify_admins(f"🎯 Видано бонусів за планами: {len(awards)}")
    return awards


def format_progress(items):
    if not items:
        return "Активних планів немає."
    lines = []
    for it in items:
        r = it["rule"]
        bar_len = 10
        filled = min(bar_len, int(bar_len * it["have"] / max(it["need"], 1)))
        bar = "▰" * filled + "▱" * (bar_len - filled)
        mark = "✅" if it["awarded"] else "🎯"
        lines.append(
            f"{mark} {r['title']}\n   {bar} {it['have']}/{it['need']} "
            f"{METRICS[r['metric']]} · бонус {r['bonus']} грн · до {it['ends']}"
        )
    return "\n".join(lines)

==================================================================
ФАЙЛ: app/reminders.py
==================================================================
"""Нагадування: посилка чекає на пошті, ліди без руху, залишки."""
from datetime import datetime, timedelta

from . import core


async def _already(cid, kind):
    return await core.q("SELECT 1 FROM reminders_sent WHERE client_id=? AND kind=?", (cid, kind), one=True)


async def _mark(cid, kind):
    await core.q(
        "INSERT OR REPLACE INTO reminders_sent VALUES(?,?,?)", (cid, kind, core.now()), commit=True
    )


async def last_change(cid):
    row = await core.q("SELECT MAX(ts) t FROM history WHERE client_id=?", (cid,), one=True)
    return row["t"] if row and row["t"] else None


async def parcels_waiting():
    """Клієнти зі статусом «Прибуло на пошту» довше N днів — нагадати співробітнику."""
    days = int(await core.setting("remind_days") or 3)
    limit = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    sent = 0
    rows = await core.q(
        "SELECT c.*,u.tg_id stg FROM clients c LEFT JOIN users u ON u.id=c.staff_id WHERE c.status='arrived'"
    )
    for c in rows:
        ts = await last_change(c["id"])
        if not ts or ts > limit or await _already(c["id"], "arrived"):
            continue
        tpl = await core.q("SELECT body FROM templates WHERE title LIKE 'Нагадування%' LIMIT 1", one=True)
        text = (
            f"📬 Клієнт #{c['id']} ({c['fio'] or c['username'] or c['phone']}) не забирає посилку "
            f"вже {days}+ дн. ТТН: {c['ttn'] or '—'}.\nМожна надіслати йому:\n"
            f"{tpl['body'] if tpl else 'Нагадуємо забрати посилку.'}"
        )
        await core.notify(c["stg"], text)
        await _mark(c["id"], "arrived")
        sent += 1
    return sent


async def stale_leads(hours=24):
    """Ліди у статусах new/work без змін довше за `hours` — звіт адміну (раз на добу)."""
    limit = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    today = datetime.now().strftime("%Y-%m-%d")
    stale = []
    rows = await core.q(
        "SELECT c.*,u.name sname FROM clients c LEFT JOIN users u ON u.id=c.staff_id WHERE c.status IN('new','work')"
    )
    for c in rows:
        ts = await last_change(c["id"])
        if ts and ts < limit:
            stale.append(c)
    return stale, today


async def stale_report():
    stale, today = await stale_leads()
    fresh = [c for c in stale if not await _already(c["id"], f"stale:{today}")]
    if not fresh:
        return 0
    lines = [f"#{c['id']} {c['fio'] or c['username'] or c['phone']} — {c['sname'] or ''}" for c in fresh[:25]]
    await core.notify_admins(f"⏰ Ліди без руху понад 24 год ({len(fresh)}):\n" + "\n".join(lines))
    for c in fresh:
        await _mark(c["id"], f"stale:{today}")
    return len(fresh)


async def run_all():
    return {"parcels": await parcels_waiting(), "stale": await stale_report()}

==================================================================
ФАЙЛ: app/xlsx_export.py
==================================================================
"""Багатосторінковий Excel-звіт (openpyxl)."""
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import core

HEAD_FILL = PatternFill("solid", fgColor="2481CC")
HEAD_FONT = Font(bold=True, color="FFFFFF")


def _sheet(wb, title, headers, rows, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center")
    for r in rows:
        ws.append(list(r))
    for i, h in enumerate(headers, 1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows[:200]]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(width, 45)
    ws.freeze_panes = "A2"
    return ws


async def build(days=0):
    s = await core.stats(days)
    wb = Workbook()
    _sheet(
        wb,
        "Зведення",
        ["Показник", "Значення"],
        [
            ["Клієнтів", s["clients"]],
            ["Продажів", s["sales"]],
            ["Конверсія, %", s["conv"]],
            ["Оборот, грн", s["revenue"]],
            ["Виплати команді, грн", s["expenses"]],
            ["Чистий прибуток, грн", s["profit"]],
        ],
        first=True,
    )
    clients = await core.q(
        """SELECT c.id,c.created,u.name staff,c.fio,c.username,c.phone,c.city,c.branch,p.name product,
           c.color,st.title status,c.ttn,c.payout,c.note
           FROM clients c LEFT JOIN users u ON u.id=c.staff_id LEFT JOIN products p ON p.id=c.product_id
           LEFT JOIN statuses st ON st.code=c.status ORDER BY c.id DESC"""
    )
    _sheet(
        wb,
        "Клієнти",
        ["ID", "Створено", "Співробітник", "ПІБ", "Username", "Телефон", "Місто", "Відділення", "Товар", "Колір", "Статус", "ТТН", "Виплата", "Нотатка"],
        [list(c.values()) for c in clients],
    )
    team = []
    for u in await core.q("SELECT * FROM users ORDER BY id"):
        b = await core.balance(u["id"])
        team.append([u["id"], u["name"], u["username"], u["tg_id"], u["role"], u["status"], u["tags"], u["grp"], u["rate"], b["pending"], b["due"], b["paid"]])
    _sheet(
        wb,
        "Команда і баланси",
        ["ID", "Ім'я", "Username", "Telegram ID", "Роль", "Статус", "Теги", "Група", "Ставка", "Очікує", "До виплати", "Виплачено"],
        team,
    )
    led = await core.q(
        "SELECT l.ts,u.name,l.kind,l.amount,l.client_id,l.comment FROM ledger l LEFT JOIN users u ON u.id=l.staff_id ORDER BY l.id DESC"
    )
    _sheet(wb, "Рух коштів", ["Дата", "Співробітник", "Тип", "Сума", "Клієнт", "Коментар"], [list(r.values()) for r in led])
    prods = await core.q("SELECT id,name,category,price,payout,stock,hidden FROM products")
    _sheet(wb, "Товари", ["ID", "Назва", "Категорія", "Ціна", "Виплата", "Залишок", "Прихований"], [list(p.values()) for p in prods])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

==================================================================
ФАЙЛ: app/middleware.py
==================================================================
"""Антифлуд і логування помилок для aiogram."""
import logging
import time
from collections import defaultdict, deque

from aiogram import BaseMiddleware

log = logging.getLogger("rkify")


class AntiFlood(BaseMiddleware):
    """Не більше `limit` подій від одного користувача за `window` секунд."""

    def __init__(self, limit=8, window=5.0):
        self.limit = limit
        self.window = window
        self.hits = defaultdict(deque)

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)
        now = time.monotonic()
        q = self.hits[user.id]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            log.warning("flood from %s", user.id)
            if hasattr(event, "answer") and not hasattr(event, "data"):
                if len(q) == self.limit:
                    q.append(now)
                    await event.answer("⏳ Занадто часто, зачекайте кілька секунд.")
            return None
        q.append(now)
        return await handler(event, data)


class ErrorLogger(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception:
            log.exception("handler failed")
            target = getattr(event, "message", None) or event
            try:
                await target.answer("⚠️ Сталася помилка. Спробуйте ще раз або зверніться до адміна.")
            except Exception:
                pass
            return None

==================================================================
ФАЙЛ: webapp/index.html
==================================================================
<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>RKIFY SHOP</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="extra.js"></script>
<style>
:root{--bg:var(--tg-theme-bg-color,#fff);--tx:var(--tg-theme-text-color,#111);--hint:var(--tg-theme-hint-color,#888);--btn:var(--tg-theme-button-color,#2481cc);--btx:var(--tg-theme-button-text-color,#fff);--sec:var(--tg-theme-secondary-bg-color,#f2f2f5)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px -apple-system,Segoe UI,Roboto,sans-serif;padding-bottom:70px}
#v{padding:12px}.card{background:var(--sec);border-radius:12px;padding:12px;margin-bottom:10px}
nav{position:fixed;bottom:0;left:0;right:0;display:flex;background:var(--sec);padding-bottom:env(safe-area-inset-bottom)}
nav button{flex:1;border:0;background:none;color:var(--hint);padding:10px 2px;font-size:12px}nav button.on{color:var(--btn);font-weight:600}
input,textarea,select{width:100%;padding:10px;margin:4px 0;border:1px solid #8884;border-radius:10px;background:var(--bg);color:var(--tx);font-size:15px}
.b{background:var(--btn);color:var(--btx);border:0;border-radius:10px;padding:10px 14px;margin:3px 3px 3px 0;font-size:14px}.b.g{background:#8883;color:var(--tx)}.b.r{background:#d33}
.row{display:flex;gap:8px}.row>*{flex:1}small,.h{color:var(--hint)}pre{white-space:pre-wrap;background:var(--bg);padding:8px;border-radius:8px;margin:4px 0}h3{margin:6px 0}
.big{font-size:22px;font-weight:700}.tag{background:#8883;border-radius:8px;padding:2px 7px;font-size:12px}
</style></head><body>
<div id="v">Завантаження…</div>
<nav id="nav"></nav>
<script>
const tg=Telegram.WebApp;tg.ready();tg.expand();
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let ME,tab='promo',STAT=[];
async function api(p,o={}){const r=await fetch('/api'+p,{method:o.method||(o.body?'POST':'GET'),headers:{'Content-Type':'application/json','X-Init-Data':tg.initData},body:o.body?JSON.stringify(o.body):undefined});
 if(!r.ok){let t=await r.text();throw new Error(r.status==403?'Немає доступу. Подайте заявку в чаті бота (/start)':t)}return r.json()}
const copy=t=>{try{navigator.clipboard.writeText(t)}catch(e){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()};tg.HapticFeedback?.notificationOccurred('success');tg.showAlert?.('Скопійовано')};

function ask(label,def=''){return new Promise(res=>{const o=document.createElement('div');o.style.cssText='position:fixed;inset:0;background:#0007;display:flex;align-items:center;justify-content:center;z-index:99;padding:20px';
 o.innerHTML=`<div class="card" style="width:100%;max-width:420px;background:var(--bg)"><b>${esc(label)}</b><input id="_ask" value="${esc(def)}"><div class="row"><button class="b g" id="_no">Скасувати</button><button class="b" id="_ok">OK</button></div></div>`;
 document.body.appendChild(o);const i=o.querySelector('#_ask');i.focus();const done=v=>{o.remove();res(v)};
 o.querySelector('#_ok').onclick=()=>done(i.value);o.querySelector('#_no').onclick=()=>done(null);i.onkeydown=e=>{if(e.key=='Enter')done(i.value)}})}
const yes=t=>new Promise(r=>tg.showConfirm?tg.showConfirm(t,r):r(true));
const stTitle=c=>(STAT.find(s=>s.code==c)||{}).title||c;
async function boot(){try{const m=await api('/me');ME=m.user;STAT=m.statuses;nav();go(tab)}catch(e){$('#v').innerHTML='<div class="card">'+esc(e.message)+'</div>'}}
function nav(){const t=[['promo','📦','Промо'],['new','➕','Клієнт'],['mine','📋','Заявки'],['bal','💰','Баланс']];if(ME.role=='admin')t.push(['adm','🛠','Адмін']);
 $('#nav').innerHTML=t.map(x=>`<button id="n_${x[0]}" onclick="go('${x[0]}')">${x[1]}<br>${x[2]}</button>`).join('')}
async function go(t){tab=t;document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.id=='n_'+t));$('#v').innerHTML='…';try{await VIEWS[t]()}catch(e){tg.showAlert(e.message)}}
const VIEWS={
async promo(){const p=await api('/products');$('#v').innerHTML=p.map(x=>`<div class="card"><h3>${esc(x.name)} <span class="tag">${x.price} грн</span></h3><small>Виплата ${x.payout} грн · залишок ${x.stock}</small><p>${esc(x.full||x.short)}</p>
 ${[['📸 Instagram',x.ad_ig],['🎵 TikTok',x.ad_tt],['✈️ Telegram',x.ad_tg],['#️⃣ Хештеги',x.hashtags]].filter(a=>a[1]).map(a=>`<b>${a[0]}</b><pre>${esc(a[1])}</pre><button class="b g" onclick="copy(this.previousElementSibling.textContent)">Копіювати</button>`).join('')}
 ${x.faq?'<p><b>❓ Скрипти</b></p>'+x.faq.split('\n').filter(l=>l.includes('|')).map(l=>`<div><b>${esc(l.split('|')[0])}</b><pre>${esc(l.split('|').slice(1).join('|'))}</pre></div>`).join(''):''}</div>`).join('')},
async new(){const p=await api('/products');window._p=p;$('#v').innerHTML=`<div class="card"><b>Швидка вставка</b><textarea id="raw" rows="4" placeholder="Вставте @username, телефон, ПІБ, місто, відділення, товар…"></textarea><button class="b" onclick="parse()">🔍 Розпізнати</button></div>
 <div class="card"><div id="dup"></div><input id="fio" placeholder="ПІБ"><input id="phone" placeholder="Телефон"><input id="username" placeholder="@username"><div class="row"><input id="city" placeholder="Місто"><input id="branch" placeholder="Відділення / поштомат"></div>
 <select id="prod"><option value="">— Товар —</option>${p.filter(x=>!x.hidden).map(x=>`<option value="${x.id}">${esc(x.name)} — ${x.price} грн</option>`).join('')}</select><input id="color" placeholder="Колір"><button class="b" onclick="save()">✅ Відправити</button></div>`},
async mine(q=''){const c=await api('/clients?q='+encodeURIComponent(q));$('#v').innerHTML=`<input placeholder="🔎 Пошук (ПІБ, телефон, ТТН)" value="${esc(q)}" onchange="VIEWS.mine(this.value)">`+
 (c.map(x=>`<div class="card" onclick="open_(${x.id})"><b>#${x.id} ${esc(x.fio||x.username||x.phone)}</b> <span class="tag">${esc(x.st_title)}</span><br><small>${esc(x.pname||'')} · ${esc(x.city||'')} ${x.ttn?'· ТТН '+esc(x.ttn):''}</small></div>`).join('')||'<p class="h">Заявок ще немає</p>')},
async bal(){const m=await api('/me');const c=m.cabinet;$('#v').innerHTML=`<div class="card"><h3>${esc(ME.name||'')}</h3><small>У роботі ${c.active} · успішних ${c.success} · рейтинг ${c.rank||'—'}/${c.team}</small></div>
 <div class="row"><div class="card"><small>⏳ В очікуванні</small><div class="big">${c.pending}</div></div><div class="card"><small>💵 До виплати</small><div class="big">${c.due}</div></div><div class="card"><small>✅ Виплачено</small><div class="big">${c.paid}</div></div></div>
 <div class="card"><input id="det" placeholder="Картка / IBAN" value="${esc(ME.details||'')}"><button class="b" onclick="reqPay()">💸 Запросити виплату</button></div>`},
async adm(){$('#v').innerHTML=`<div class="row"><button class="b" onclick="A.stats(7)">📊 Статистика</button><button class="b" onclick="A.team()">👥 Команда</button></div><div class="row"><button class="b" onclick="A.pay()">💸 Виплати</button><button class="b" onclick="A.all()">📋 Клієнти</button></div><div class="row"><button class="b" onclick="A.prod()">📦 Товари</button></div><div id="adm"></div>`;A.stats(7)}};
async function parse(){const d=await api('/parse',{body:{text:$('#raw').value}});for(const k of['fio','phone','username','city','branch','color'])if(d[k])$('#'+k).value=d[k];if(d.product_id)$('#prod').value=d.product_id;
 $('#dup').innerHTML=d.dupes.length?'<div class="card" style="background:#f9a8">⚠️ Можливий дубль: '+d.dupes.map(x=>`#${x.id} (${esc(x.sname||x.suser||'')}, ${x.created.slice(0,10)})`).join(', ')+'</div>':''}
async function save(){const b={fio:$('#fio').value,phone:$('#phone').value,username:$('#username').value,city:$('#city').value,branch:$('#branch').value,color:$('#color').value,product_id:$('#prod').value?+$('#prod').value:null};
 if(!b.phone&&!b.username)return tg.showAlert('Вкажіть телефон або @username');await api('/clients',{body:b});tg.showAlert('✅ Клієнта додано');go('mine')}
async function open_(id){const c=await api('/clients/'+id);const a=ME.role=='admin';
 $('#v').innerHTML=`<button class="b g" onclick="go('${a?'adm':'mine'}')">← Назад</button><div class="card"><h3>#${c.id} ${esc(c.fio||'')}</h3><pre id="cp">${esc((c.fio||'')+'\n'+(c.phone||'')+'\n'+(c.city||'')+', '+(c.branch||'')+'\n'+(c.pname||'')+' '+(c.color||''))}</pre><button class="b g" onclick="copy($('#cp').textContent)">📋 Копіювати для пошти</button>
 <p>@${esc(c.username||'—')} · ${esc(stTitle(c.status))} ${c.ttn?'· ТТН '+esc(c.ttn):''}<br>💰 ${c.payout} грн · додав ${esc(c.sname||'')}</p>
 ${a?STAT.map(s=>`<button class="b g" onclick="setSt(${c.id},'${s.code}','${s.kind}')">${esc(s.title)}</button>`).join(''):''}</div>
 <div class="card"><b>🕘 Історія</b>${c.history.map(h=>`<div><small>${h.ts.slice(5,16)}</small> ${esc(h.text)}</div>`).join('')}</div>`}
async function setSt(id,code,kind){let note='';if(kind=='ttn'){note=await ask('Номер ТТН');if(note===null)return}if(kind=='fail'){note=await ask('Причина');if(note===null)return};note=note||'';await api(`/clients/${id}/status`,{body:{code,note}});open_(id)}
async function reqPay(){try{await api('/payout/request',{body:{details:$('#det').value}});tg.showAlert('✅ Запит надіслано')}catch(e){tg.showAlert('Немає коштів до виплати')}}
const A={async stats(d){const s=await api('/admin/stats?days='+d);$('#adm').innerHTML=`<div class="row">${[1,7,30,0].map(x=>`<button class="b g" onclick="A.stats(${x})">${x||'Все'}${x?' дн':''}</button>`).join('')}</div>
 <div class="card">Клієнтів <b>${s.clients}</b> · Продажів <b>${s.sales}</b> · Конверсія <b>${s.conv}%</b><br>Оборот <b>${s.revenue}</b> · Виплати <b>${s.expenses}</b> · Прибуток <b>${s.profit}</b></div>
 <div class="card"><b>🏆 Товари</b>${s.top_products.map((p,i)=>`<div>${i+1}. ${esc(p.name)} — ${p.n}</div>`).join('')}<br><b>👥 Лідерборд</b>${s.top_staff.map((p,i)=>`<div>${i+1}. ${esc(p.name||p.username)} — ${p.n}</div>`).join('')}</div>`},
 async team(){const t=await api('/admin/team');$('#adm').innerHTML=`<div class="card"><input id="nu" placeholder="ID або @username"><button class="b" onclick="U('add',$('#nu').value)">➕ Додати</button></div>`+
  t.map(u=>`<div class="card"><b>${esc(u.name||'')}</b> @${esc(u.username||'—')} <span class="tag">${u.status}</span> <span class="tag">${esc(u.tags||'')}</span> <span class="tag">${esc(u.grp||'')}</span><br><small>До виплати ${u.balance.due} · очікує ${u.balance.pending} · ставка ${u.rate||'—'}</small><br>
  ${u.status=='pending'?`<button class="b" onclick="U('active','${u.tg_id||'@'+u.username}')">✅ Прийняти</button><button class="b r" onclick="U('banned','${u.tg_id||'@'+u.username}')">❌</button>`:''}
  ${u.status=='active'?`<button class="b g" onclick="U('frozen','${u.tg_id||'@'+u.username}')">❄️ Заморозити</button>`:`<button class="b g" onclick="U('active','${u.tg_id||'@'+u.username}')">▶️ Активувати</button>`}
  <button class="b g" onclick="U2('tag','${u.tg_id||'@'+u.username}','Тег')">🏷</button><button class="b g" onclick="U2('group','${u.tg_id||'@'+u.username}','Група')">👥</button><button class="b g" onclick="U2('rate','${u.tg_id||'@'+u.username}','Ставка (порожньо=за товаром)')">💲</button>
  <button class="b g" onclick="U2('bonus','${u.tg_id||'@'+u.username}','Бонус, грн')">🎁</button><button class="b g" onclick="U2('fine','${u.tg_id||'@'+u.username}','Штраф, грн')">⚠️</button></div>`).join('')},
 async pay(){const r=await api('/admin/payouts');$('#adm').innerHTML=r.map(x=>`<div class="card"><b>#${x.id} ${esc(x.name)}</b> — ${x.amount} грн <span class="tag">${x.status}</span><br><pre>${esc(x.details)}</pre>${x.status=='new'?`<button class="b" onclick="P(${x.id},true)">✅ Виплатити</button><button class="b r" onclick="P(${x.id},false)">❌</button>`:''}</div>`).join('')||'<p class="h">Немає запитів</p>'},
 async all(){const c=await api('/clients?all=1');$('#adm').innerHTML=c.map(x=>`<div class="card" onclick="open_(${x.id})"><b>#${x.id} ${esc(x.fio||x.username||x.phone)}</b> <span class="tag">${esc(x.st_title)}</span><br><small>${esc(x.sname||'')} · ${esc(x.pname||'')}</small></div>`).join('')},
 async prod(){const p=await api('/products');window._p=p;$('#adm').innerHTML=`<button class="b" onclick="PF()">➕ Новий товар</button>`+p.map(x=>`<div class="card"><b>${esc(x.name)}</b> ${x.hidden?'🙈':''}<br><small>${x.price}/${x.payout} грн · залишок ${x.stock}</small><br><button class="b g" onclick="PF(${x.id})">✏️</button><button class="b g" onclick="PH(${x.id})">${x.hidden?'👁':'🙈'}</button><button class="b r" onclick="PD(${x.id})">🗑</button></div>`).join('')}};
async function U(a,i,v=''){await api('/admin/user',{body:{ident:String(i),action:a,value:v}});A.team()}
async function U2(a,i,l){const v=await ask(l);if(v!==null)U(a,i,v)}
async function P(id,ok){const c=await ask('Коментар / чек');if(c===null)return;await api('/admin/payouts/'+id,{body:{approve:ok,comment:c}});A.pay()}
const PFIELDS=[['name','Назва'],['category','Категорія'],['price','Ціна'],['payout','Виплата'],['stock','Залишок'],['short','Короткий опис'],['full','Повний опис'],['ad_ig','Реклама Instagram'],['ad_tt','Реклама TikTok'],['ad_tg','Реклама Telegram'],['hashtags','Хештеги'],['faq','Скрипти (питання|відповідь, кожне з нового рядка)']];
function PF(id){const p=(window._p||[]).find(x=>x.id==id)||{};$('#adm').innerHTML=`<div class="card"><h3>${id?'Редагувати':'Новий'} товар</h3>`+PFIELDS.map(f=>`<small>${f[1]}</small><textarea rows="${['full','faq'].includes(f[0])?4:1}" id="pf_${f[0]}">${esc(p[f[0]]??'')}</textarea>`).join('')+`<button class="b" onclick="PS(${id||0},${p.hidden||0})">💾 Зберегти</button></div>`}
async function PS(id,h){const b={id:id||null,hidden:h};for(const f of PFIELDS){let v=$('#pf_'+f[0]).value;b[f[0]]=['price','payout','stock'].includes(f[0])?+v||0:v}await api('/admin/product',{body:b});A.prod()}
async function PH(id){const p=window._p.find(x=>x.id==id);await api('/admin/product',{body:{...p,hidden:p.hidden?0:1}});A.prod()}
async function PD(id){if(await yes('Видалити товар?')){await api('/admin/product/'+id,{method:'DELETE'});A.prod()}}
if(window.EXTRA_INIT)EXTRA_INIT();
boot();
</script></body></html>

==================================================================
ФАЙЛ: webapp/extra.js
==================================================================
/* Розширення Mini App: плани й бонуси, топ, шаблони, розсилка, налаштування, аудит.
   Підключається до index.html; EXTRA_INIT викликається після оголошення VIEWS/A. */
window.EXTRA_INIT = function () {
  const escx = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const bar = (have, need) => {
    const n = 10;
    const f = Math.min(n, Math.round((n * have) / Math.max(need, 1)));
    return '▰'.repeat(f) + '▱'.repeat(n - f);
  };

  // ---- Баланс: додаємо плани та топ тижня ----
  const origBal = VIEWS.bal;
  VIEWS.bal = async function () {
    await origBal();
    const [plans, top] = await Promise.all([api('/x/progress'), api('/x/leaderboard?days=7')]);
    const medals = ['🥇', '🥈', '🥉'];
    $('#v').insertAdjacentHTML(
      'beforeend',
      `<div class="card"><h3>🎯 Мої плани</h3>` +
        (plans
          .map(
            (p) => `<div style="margin:8px 0"><b>${p.awarded ? '✅' : '🎯'} ${escx(p.title)}</b><br>
          <span>${bar(p.have, p.need)}</span> ${p.have}/${p.need} · бонус ${p.bonus} грн<br><small>до ${escx(p.ends)}</small></div>`
          )
          .join('') || '<small>Активних планів немає</small>') +
        `</div><div class="card"><h3>🏆 Топ тижня</h3>` +
        (top.map((t, i) => `<div>${medals[i] || i + 1 + '.'} ${escx(t.name || t.username)} — ${t.n}</div>`).join('') ||
          '<small>Поки немає продажів</small>') +
        `</div><div class="card"><h3>🧰 Шаблони для клієнтів</h3><div id="tpls">…</div></div>`
    );
    const tpls = await api('/templates');
    $('#tpls').innerHTML = tpls
      .map(
        (t) => `<b>${escx(t.title)}</b><pre>${escx(t.body)}</pre><button class="b g" onclick="copy(this.previousElementSibling.textContent)">Копіювати</button>`
      )
      .join('');
  };

  // ---- Адмінка: додаткові розділи ----
  const origAdm = VIEWS.adm;
  VIEWS.adm = async function () {
    await origAdm();
    $('#v').insertAdjacentHTML(
      'afterbegin',
      `<div class="row"><button class="b g" onclick="AX.rules()">🎯 Плани</button><button class="b g" onclick="AX.tpl()">🧰 Шаблони</button></div>
       <div class="row"><button class="b g" onclick="AX.bc()">📢 Розсилка</button><button class="b g" onclick="AX.set()">⚙️ Налаштування</button></div>
       <div class="row"><button class="b g" onclick="AX.audit()">🧾 Журнал</button><button class="b g" onclick="AX.xlsx()">📊 Excel в чат</button></div>`
    );
  };

  window.AX = {
    async rules() {
      const r = await api('/x/rules');
      $('#adm').innerHTML =
        `<div class="card"><h3>Новий план</h3>
        <input id="r_t" placeholder="Назва (напр. 5 клієнтів за тиждень)">
        <select id="r_m"><option value="success">Успішних (забрано)</option><option value="clients">Переданих клієнтів</option></select>
        <div class="row"><input id="r_th" type="number" placeholder="Поріг"><input id="r_d" type="number" placeholder="Днів" value="7"><input id="r_b" type="number" placeholder="Бонус грн"></div>
        <button class="b" onclick="AX.ruleSave()">💾 Створити</button></div>` +
        r
          .map(
            (x) => `<div class="card"><b>${escx(x.title)}</b><br><small>${x.threshold} (${x.metric}) за ${x.days} дн. → +${x.bonus} грн</small><br>
          <button class="b r" onclick="AX.ruleDel(${x.id})">🗑 Видалити</button></div>`
          )
          .join('');
    },
    async ruleSave() {
      const b = {
        title: $('#r_t').value,
        metric: $('#r_m').value,
        threshold: +$('#r_th').value,
        days: +$('#r_d').value || 7,
        bonus: +$('#r_b').value,
      };
      if (!b.title || !b.threshold || !b.bonus) return tg.showAlert('Заповніть назву, поріг і бонус');
      await api('/x/rules', { body: b });
      AX.rules();
    },
    async ruleDel(id) {
      if (await yes('Видалити правило?')) {
        await api('/x/rules/' + id, { method: 'DELETE' });
        AX.rules();
      }
    },
    async tpl() {
      const t = await api('/templates');
      $('#adm').innerHTML =
        `<div class="card"><h3>Новий шаблон</h3><input id="t_t" placeholder="Назва"><textarea id="t_b" rows="4" placeholder="Текст (можна {ttn})"></textarea>
        <button class="b" onclick="AX.tplSave()">💾 Додати</button></div>` +
        t
          .map(
            (x) => `<div class="card"><b>${escx(x.title)}</b><pre>${escx(x.body)}</pre><button class="b r" onclick="AX.tplDel(${x.id})">🗑</button></div>`
          )
          .join('');
    },
    async tplSave() {
      await api('/x/templates', { body: { title: $('#t_t').value, body: $('#t_b').value } });
      AX.tpl();
    },
    async tplDel(id) {
      await api('/x/templates/' + id, { method: 'DELETE' });
      AX.tpl();
    },
    bc() {
      $('#adm').innerHTML = `<div class="card"><h3>📢 Розсилка команді</h3><input id="bc_g" placeholder="Група (порожньо = всім)">
        <textarea id="bc_t" rows="5" placeholder="Текст оголошення, акції, мотивації…"></textarea><button class="b" onclick="AX.bcSend()">Надіслати</button></div>`;
    },
    async bcSend() {
      const text = $('#bc_t').value.trim();
      if (!text) return;
      if (!(await yes('Надіслати розсилку?'))) return;
      const r = await api('/x/broadcast', { body: { text, group: $('#bc_g').value.trim() } });
      tg.showAlert('✅ Надіслано: ' + r.sent);
    },
    async set() {
      const s = await api('/x/settings');
      const labels = {
        default_payout: 'Виплата за замовчуванням, грн',
        report_time: 'Час щоденного звіту (HH:MM)',
        low_stock: 'Поріг попередження про залишок',
        auto_backup: 'Авто-бекап (1/0)',
        remind_days: 'Нагадати про посилку через, днів',
      };
      $('#adm').innerHTML =
        `<div class="card"><h3>⚙️ Налаштування</h3>` +
        Object.keys(labels)
          .map((k) => `<small>${labels[k]}</small><input id="s_${k}" value="${escx(s[k])}" onchange="AX.setSave('${k}',this.value)">`)
          .join('') +
        `</div><button class="b g" onclick="AX.remind()">🔔 Запустити нагадування зараз</button>`;
    },
    async setSave(key, value) {
      await api('/x/settings', { body: { key, value } });
      tg.HapticFeedback?.notificationOccurred('success');
    },
    async remind() {
      const r = await api('/x/remind-run', { method: 'POST', body: {} });
      tg.showAlert(`Посилки: ${r.parcels}, ліди: ${r.stale}`);
    },
    async audit() {
      const a = await api('/x/audit?limit=60');
      $('#adm').innerHTML = a
        .map((x) => `<div class="card"><small>${escx(x.ts.slice(5, 16))} · ${escx(x.actor)}</small><br><b>${escx(x.action)}</b> ${escx(x.detail)}</div>`)
        .join('') || '<p class="h">Журнал порожній</p>';
    },
    async xlsx() {
      await api('/x/send-xlsx', { method: 'POST', body: {} });
      tg.showAlert('📊 Звіт надіслано вам у чат бота');
    },
  };
};

==================================================================
ФАЙЛ: tests/test_core.py
==================================================================
"""Тести бізнес-логіки: парсер, баланс, антидубль, ставки, плани.
Запуск: pytest -q
"""
import asyncio
import os
import sys
import tempfile
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import bonus_rules, core, reminders  # noqa: E402


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB", str(tmp_path / "t.db"))
    monkeypatch.setattr(core, "BOT", None)
    run(core.init())


async def make_staff(tg=1, name="Тест", rate=None):
    await core.q(
        "INSERT INTO users(tg_id,username,name,status,rate,created) VALUES(?,?,?,?,?,?)",
        (tg, f"u{tg}", name, "active", rate, core.now()),
        commit=True,
    )
    return await core.q("SELECT * FROM users WHERE tg_id=?", (tg,), one=True)


# ---------- парсер ----------
def test_normphone_variants():
    assert core.normphone("0671234567") == "+380671234567"
    assert core.normphone("380671234567") == "+380671234567"
    assert core.normphone("+380 67 123 45 67".replace(" ", "")) == "+380671234567"


def test_parse_labeled_block():
    d = core.parse_text("ПІБ: Іваненко Іван Іванович\nТелефон: 067 123 45 67\nМісто: Київ\nВідділення: 15\nТовар: ANC LX-10\nКолір: чорний\n@ivan_k")
    assert d["fio"] == "Іваненко Іван Іванович"
    assert d["phone"] == "+380671234567"
    assert d["city"] == "Київ"
    assert d["branch"] == "15"
    assert d["color"] == "чорний"
    assert d["username"] == "ivan_k"


def test_parse_free_text():
    d = core.parse_text("Клієнт @petro_77 тел 0501234567 Петренко Петро м. Львів відділення №7")
    assert d["username"] == "petro_77"
    assert d["phone"] == "+380501234567"
    assert d["city"] == "Львів"
    assert "7" in d["branch"]


def test_parse_nothing():
    d = core.parse_text("привіт, як справи")
    assert "phone" not in d and "username" not in d


def test_match_product():
    d = core.parse_text("Товар: anc lx-10")
    p = run(core.match_product(d, "Товар: anc lx-10"))
    assert p and "LX-10" in p["name"]


# ---------- клієнти й баланс ----------
def test_accrual_on_done_and_reversal():
    async def go():
        u = await make_staff()
        cid = await core.create_client(u, dict(fio="А Б", phone="+380671111111", product_id=1), notify=False)
        b0 = await core.balance(u["id"])
        assert b0 == {"pending": 100, "due": 0, "paid": 0}
        await core.set_status(cid, "done")
        b1 = await core.balance(u["id"])
        assert b1 == {"pending": 0, "due": 100, "paid": 0}
        await core.set_status(cid, "return", note="брак")
        b2 = await core.balance(u["id"])
        assert b2["due"] == 0
        # повторний «done» після reversal не нараховує вдруге
        await core.set_status(cid, "done")
        assert (await core.balance(u["id"]))["due"] == 0

    run(go())


def test_no_double_accrual():
    async def go():
        u = await make_staff()
        cid = await core.create_client(u, dict(phone="+380671111111", product_id=1), notify=False)
        await core.set_status(cid, "done")
        await core.set_status(cid, "done")
        assert (await core.balance(u["id"]))["due"] == 100

    run(go())


def test_payout_reduces_due():
    async def go():
        u = await make_staff()
        cid = await core.create_client(u, dict(phone="+380671111111", product_id=1), notify=False)
        await core.set_status(cid, "done")
        await core.add_ledger(u["id"], -100, "payout", "чек")
        assert await core.balance(u["id"]) == {"pending": 0, "due": 0, "paid": 100}

    run(go())


def test_bonus_and_penalty():
    async def go():
        u = await make_staff()
        await core.add_ledger(u["id"], 200, "bonus")
        await core.add_ledger(u["id"], -50, "penalty")
        assert (await core.balance(u["id"]))["due"] == 150

    run(go())


def test_stock_decrements_on_done():
    async def go():
        u = await make_staff()
        before = (await core.q("SELECT stock FROM products WHERE id=1", one=True))["stock"]
        cid = await core.create_client(u, dict(phone="+380671111111", product_id=1), notify=False)
        await core.set_status(cid, "done")
        after = (await core.q("SELECT stock FROM products WHERE id=1", one=True))["stock"]
        assert after == before - 1

    run(go())


def test_dupes_by_phone_and_username():
    async def go():
        u = await make_staff()
        await core.create_client(u, dict(username="dup", phone="+380671111111"), notify=False)
        assert len(await core.find_dupes("dup", "")) == 1
        assert len(await core.find_dupes("", "+380671111111")) == 1
        assert len(await core.find_dupes("other", "+380000000000")) == 0

    run(go())


# ---------- ставки ----------
def test_rate_priority():
    async def go():
        u = await make_staff(rate=120)
        assert await core.payout_for(u, 1) == 120  # персональна ставка співробітника
        await core.q("INSERT INTO staff_rates VALUES(?,?,?)", (u["id"], 1, 150), commit=True)
        assert await core.payout_for(u, 1) == 150  # ставка на конкретний товар сильніша
        u2 = await make_staff(tg=2)
        assert await core.payout_for(u2, 1) == 100  # виплата за товаром
        assert await core.payout_for(u2, None) == 100  # дефолт із налаштувань

    run(go())


# ---------- плани ----------
def test_rule_award_once_per_bucket():
    async def go():
        u = await make_staff()
        await bonus_rules.add_rule("2 успішні", "success", 2, 7, 200)
        for i in range(2):
            cid = await core.create_client(u, dict(phone=f"+38067000000{i}", product_id=1), notify=False)
            await core.set_status(cid, "done")
        first = await bonus_rules.evaluate()
        second = await bonus_rules.evaluate()
        assert len(first) == 1 and second == []
        assert (await core.balance(u["id"]))["due"] == 200 + 200  # 2 виплати по 100 + бонус 200

    run(go())


def test_rule_not_awarded_below_threshold():
    async def go():
        u = await make_staff()
        await bonus_rules.add_rule("3 клієнти", "clients", 3, 7, 100)
        await core.create_client(u, dict(phone="+380670000001"), notify=False)
        assert await bonus_rules.evaluate() == []
        prog = await bonus_rules.progress(u["id"])
        assert prog[0]["have"] == 1 and prog[0]["need"] == 3

    run(go())


def test_rule_validation():
    with pytest.raises(ValueError):
        run(bonus_rules.add_rule("x", "bad", 1, 1, 1))
    with pytest.raises(ValueError):
        run(bonus_rules.add_rule("x", "success", 0, 1, 1))


def test_bucket_is_stable_within_period():
    d = date(2026, 11, 27)
    assert bonus_rules.bucket_of(7, d) == bonus_rules.bucket_of(7, date(2026, 11, 27))
    assert bonus_rules.bucket_start(7, bonus_rules.bucket_of(7, d)) <= "2026-11-27 00:00:00"


# ---------- статистика / експорт ----------
def test_stats_numbers():
    async def go():
        u = await make_staff()
        a = await core.create_client(u, dict(phone="+380670000001", product_id=1), notify=False)
        await core.create_client(u, dict(phone="+380670000002", product_id=1), notify=False)
        await core.set_status(a, "done")
        s = await core.stats(0)
        assert s["clients"] == 2 and s["sales"] == 1 and s["conv"] == 50.0
        assert s["revenue"] == 680 and s["expenses"] == 100 and s["profit"] == 580

    run(go())


def test_export_csv_has_header_and_rows():
    async def go():
        u = await make_staff()
        await core.create_client(u, dict(fio="Тест", phone="+380670000001"), notify=False)
        data = (await core.export_csv()).decode("utf-8-sig")
        assert data.splitlines()[0].startswith("id,")
        assert "Тест" in data

    run(go())


def test_audit_written_on_status_change():
    async def go():
        u = await make_staff()
        cid = await core.create_client(u, dict(phone="+380670000001"), notify=False)
        await core.set_status(cid, "work", by="адмін")
        rows = await core.q("SELECT * FROM audit WHERE action='status'")
        assert rows and "work" in rows[0]["detail"]

    run(go())


def test_reminder_only_for_old_arrived():
    async def go():
        u = await make_staff()
        cid = await core.create_client(u, dict(phone="+380670000001"), notify=False)
        await core.set_status(cid, "arrived")
        assert await reminders.parcels_waiting() == 0  # щойно прибуло
        await core.q("UPDATE history SET ts='2020-01-01 00:00:00' WHERE client_id=?", (cid,), commit=True)
        assert await reminders.parcels_waiting() == 1
        assert await reminders.parcels_waiting() == 0  # вдруге не нагадує

    run(go())

==================================================================
ФАЙЛ: deploy/Caddyfile
==================================================================
# Замініть на ваш домен (A-запис домену має вказувати на сервер).
shop.example.com {
	encode gzip
	reverse_proxy bot:8000
}

==================================================================
ФАЙЛ: deploy/rkify.service
==================================================================
# Запуск без Docker: sudo cp deploy/rkify.service /etc/systemd/system/
# sudo systemctl daemon-reload && sudo systemctl enable --now rkify
[Unit]
Description=RKIFY SHOP Telegram bot + Mini App
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=rkify
WorkingDirectory=/opt/rkify
EnvironmentFile=/opt/rkify/.env
ExecStart=/opt/rkify/venv/bin/python main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target

==================================================================
ФАЙЛ: deploy/nginx.conf
==================================================================
# Якщо замість Caddy використовуєте Nginx (сертифікат: certbot --nginx -d shop.example.com)
server {
    listen 80;
    server_name shop.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 20m;
    }
}
