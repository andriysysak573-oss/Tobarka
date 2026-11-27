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
async def notify(tg_id, text, kw):
if BOT and tg_id:
try:
await BOT.send_message(tg_id, text, kw)
except Exception:
pass
async def admins():
return await q("SELECT * FROM users WHERE role='admin' AND status='active' AND tg_id IS NOT NULL")
async def notify_admins(text, kw):
for a in await admins():
await notify(a["tg_id"], text, kw)
async def start_user(tg, admin_ids):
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
m = re.match(r"\s*([^:—-]{2,15})\s*[:—-]\s*(.+)", line)
if m and m.group(1).strip().lower().rstrip(".") in LABELS:
d[LABELS[m.group(1).strip().lower().rstrip(".")]] = m.group(2).strip()
u = re.search(r"@([A-Za-z0-9_]{4,32})", t)
if u:
d["username"] = u.group(1).lower()
if not d.get("phone"):
p = re.search(r"(?:+?38)?\s*(?0\d{2})?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}", t)
if p:
d["phone"] = p.group(0)
if d.get("phone"):
d["phone"] = normphone(d["phone"])
if not d.get("city"):
m = re.search(r"(?:м.|місто)\s*([А-ЯІЇЄҐA-Z][\w'-]+)", t)
if m:
d["city"] = m.group(1)
if not d.get("branch"):
m = re.search(r"((?:відділення|поштомат|вд.?)\s*№?\s*\d+)", t, re.I)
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
tot = (await q("SELECT COUNT() n FROM clients WHERE staff_id=?", (u["id"],), one=True))["n"]
act = (await q("SELECT COUNT() n FROM clients c JOIN statuses s ON s.code=c.status WHERE c.staff_id=? AND s.kind IN('active','ttn')", (u["id"],), one=True))["n"]
ok = (await q("SELECT COUNT(*) n FROM clients WHERE staff_id=? AND status='done'", (u["id"],), one=True))["n"]
r, n = await rating(u["id"])
return {b, "total": tot, "active": act, "success": ok, "rank": r, "team": n}
async def stats(days=7):
since = "1970-01-01 00:00:00" if not days else (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
tot = (await q("SELECT COUNT() n FROM clients WHERE created>=?", (since,), one=True))["n"]
ok = await q("SELECT COUNT() n, COALESCE(SUM(p.price),0) rev FROM clients c LEFT JOIN products p ON p.id=c.product_id WHERE c.status='done' AND c.created>=?", (since,), one=True)
exp = (await q("SELECT COALESCE(SUM(amount),0) s FROM ledger WHERE kind IN('accrual','reversal','bonus','penalty') AND ts>=?", (since,), one=True))["s"]
top_p = await q("SELECT p.name,COUNT() n FROM clients c JOIN products p ON p.id=c.product_id WHERE c.status='done' AND c.created>=? GROUP BY p.id ORDER BY n DESC LIMIT 5", (since,))
top_s = await q("SELECT u.name,u.username,COUNT() n FROM clients c JOIN users u ON u.id=c.staff_id WHERE c.status='done' AND c.created>=? GROUP BY u.id ORDER BY n DESC LIMIT 5", (since,))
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
def backup(path=None):
path = path or os.path.join(os.path.dirname(DB) or ".", "backup.db")
os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
src = sqlite3.connect(DB)
dst = sqlite3.connect(path)
src.backup(dst)
dst.close()
src.close()
return path
