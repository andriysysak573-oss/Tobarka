from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, BufferedInputFile, FSInputFile
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
import os, html
from . import core
router = Router()
E = html.escape
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()]
WEBAPP_URL = os.getenv("WEBAPP_URL", "").rstrip("/")
class S(StatesGroup):
wiz = State()
payout_details = State()
status_note = State()
payout_done = State()
note = State()
def ib(rows):
return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in r] for r in rows])
def main_kb(u):
rows = []
if WEBAPP_URL:
rows.append([KeyboardButton(text="📱 Mini App", web_app=WebAppInfo(url=WEBAPP_URL))])
rows += [
[KeyboardButton(text="➕ Новий клієнт"), KeyboardButton(text="📋 Мої заявки")],
[KeyboardButton(text="💰 Баланс"), KeyboardButton(text="📦 Промо")],
[KeyboardButton(text="🧰 Шаблони"), KeyboardButton(text="👤 Кабінет")],
]
if u["role"] == "admin":
rows.append([KeyboardButton(text="🛠 Адмін")])
return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)
async def me(m):
u = await core.q("SELECT * FROM users WHERE tg_id=?", (m.from_user.id,), one=True)
return u if u and u["status"] == "active" else None
async def need_admin(m):
u = await me(m)
return u if u and u["role"] == "admin" else None
@router.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext):
await state.clear()
u = await core.start_user(m.from_user, ADMIN_IDS)
if not u:
return await m.answer("👋 Це закрита команда. Щоб приєднатись — подайте заявку.",
reply_markup=ib([[("📝 Подати заявку", "apply")]]))
if u["status"] == "pending":
return await m.answer("⏳ Ваша заявка на розгляді. Повідомимо, коли її приймуть.")
if u["status"] != "active":
return await m.answer("⛔ Доступ тимчасово обмежено. Зверніться до адміна.")
await m.answer(f"Привіт, {E(u['name'] or 'друже')}! Оберіть дію 👇\n"
"Можна просто кинути дані клієнта одним повідомленням (@username, телефон, ПІБ, місто, відділення, товар).",
reply_markup=main_kb(u))
@router.callback_query(F.data == "apply")
async def cb_apply(c: CallbackQuery):
u = await core.apply_user(c.from_user)
if u["status"] == "active":
return await c.answer("Ви вже в команді, натисніть /start", show_alert=True)
await c.message.edit_text("✅ Заявку надіслано. Очікуйте відповіді.")
await core.notify_admins(f"📝 Заявка в команду: {u['name'] or ''} @{u['username'] or '—'} (ID {u['tg_id']})",
reply_markup=ib([[("✅ Прийняти", f"ap:ok:{u['id']}"), ("❌ Відхилити", f"ap:no:{u['id']}")]]))
@router.callback_query(F.data.startswith("ap:"))
async def cb_ap(c: CallbackQuery):
if not await need_admin(c):
return await c.answer("Лише адмін", show_alert=True)
_, act, uid = c.data.split(":")
u = await core.q("SELECT * FROM users WHERE id=?", (int(uid),), one=True)
st = "active" if act == "ok" else "banned"
await core.q("UPDATE users SET status=? WHERE id=?", (st, u["id"]), commit=True)
await c.message.edit_text(c.message.text + ("\n\n✅ Прийнято" if act == "ok" else "\n\n❌ Відхилено"))
await core.notify(u["tg_id"], "🎉 Вас прийнято в команду! Натисніть /start" if act == "ok" else "😔 Заявку відхилено.")
FIELDS = [("fio", "ПІБ отримувача"), ("phone", "Телефон"), ("username", "@username клієнта (або «-»)"),
("city", "Місто"), ("branch", "Відділення / поштомат"), ("color", "Колір (або «-»)")]
async def preview(m: Message, d: dict, files: list):
prod = await core.q("SELECT * FROM products WHERE id=?", (d.get("product_id"),), one=True) if d.get("product_id") else None
dup = await core.find_dupes(d.get("username"), d.get("phone"))
t = (f"🔍 Перевірте дані:\n👤 {E(d.get('fio') or '—')}\n@{d.get('username') or '—'} | {d.get('phone') or '—'}\n"
f"🏙 {E(d.get('city') or '—')}, {E(d.get('branch') or '—')}\n📦 {E(prod['name']) if prod else '—'} {E(d.get('color') or '')}\n"
f"📎 Файлів: {len(files)}")
if dup:
t += "\n\n⚠️ <b>Можливий дубль:</b>\n" + "\n".join(
f"#{x['id']} — додав {E(x['sname'] or '@' + (x['suser'] or ''))} {x['created']}" for x in dup[:5])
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
key = FIELDS[step][0]
val = "" if m.text.strip() == "-" else m.text.strip().lstrip("@") if key == "username" else m.text.strip()
if key == "phone":
val = core.normphone(val)
d[key] = val
step += 1
if step >= len(FIELDS):
await state.set_state(None)
await state.update_data(d=d, step=step)
return await preview(m, d, data["files"])
await state.update_data(d=d, step=step)
await m.answer(f"Крок {step + 1}/6: {FIELDS[step][1]}")
@router.callback_query(F.data.startswith("cp:"))
async def cb_pick_prod(c: CallbackQuery, state: FSMContext):
data = await state.get_data()
d = data.get("d", {})
d["product_id"] = int(c.data[3:])
await state.update_data(d=d)
await c.message.delete()
await preview(c.message, d, data.get("files", []))
@router.callback_query(F.data.startswith("cf:"))
async def cb_confirm(c: CallbackQuery, state: FSMContext):
u = await me(c)
data = await state.get_data()
if c.data == "cf:no" or not u or not data.get("d"):
await state.clear()
return await c.message.edit_text("Скасовано.")
cid = await core.create_client(u, data["d"], data.get("files", []))
await state.clear()
await c.message.edit_text(f"✅ Клієнта #{cid} додано. Статус: 🆕 Новий лід")
async def quick_capture(m: Message, state: FSMContext, text: str, files: list):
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
async def on_photo(m: Message, state: FSMContext):
u = await me(m)
if not u:
return
fid = m.photo[-1].file_id
cap = m.caption or ""
if u["role"] == "admin" and cap.startswith("/media"):
parts = cap.split()
if len(parts) > 1 and parts[1].isdigit():
pid = int(parts[1])
p = await core.q("SELECT media FROM products WHERE id=?", (pid,), one=True)
if p:
await core.q("UPDATE products SET media=? WHERE id=?", ((p["media"] + "," if p["media"] else "") + "photo:" + fid, pid), commit=True)
return await m.answer("✅ Фото додано до промо товару")
cur = await state.get_state()
if cur == S.payout_done.state:
return await on_payout_done(m, state)
data = await state.get_data()
if data.get("d") and cur is None:
files = data.get("files", []) + [fid]
await state.update_data(files=files)
return await m.answer(f"📎 Прикріплено ({len(files)})")
if not await quick_capture(m, state, cap, [fid]):
await state.update_data(d={}, files=[fid])
await m.answer("📎 Фото збережено. Тепер надішліть дані клієнта текстом (або натисніть «➕ Новий клієнт»).")
async def client_list(uid=None, limit=10, status=None):
sql = "SELECT c.*,s.title st FROM clients c LEFT JOIN statuses s ON s.code=c.status"
cond, args = [], []
if uid:
cond.append("c.staff_id=?")
args.append(uid)
if status:
cond.append("c.status=?")
args.append(status)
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
async def cb_card(c: CallbackQuery):
u = await me(c)
cid = int(c.data[3:])
cl = await core.get_client(cid)
if not u or not cl or (u["role"] != "admin" and cl["staff_id"] != u["id"]):
return await c.answer("Немає доступу", show_alert=True)
h = await core.q("SELECT * FROM history WHERE client_id=? ORDER BY id DESC LIMIT 8", (cid,))
t = f"<b>Клієнт #{cid}</b> (додав {E(cl['sname'] or '')})\n" + E(core.card_text({cl, "status": await core.status_title(cl["status"])}))
if cl["note"]:
t += f"\n📝 {E(cl['note'])}"
t += "\n\n🕘 Історія:\n" + "\n".join(f"{x['ts'][5:16]} {E(x['text'])}" for x in h)
copy_block = (f"\n\n📋 Для пошти:\n<code>{E(cl['fio'] or '')}\n{E(cl['phone'] or '')}\n"
f"{E(cl['city'] or '')}, {E(cl['branch'] or '')}\n{E(cl['pname'] or '')} {E(cl['color'] or '')}</code>")
rows = [[("📝 Нотатка", f"nt:{cid}")]]
if u["role"] == "admin":
sts = await core.q("SELECT * FROM statuses ORDER BY pos")
row = []
for s in sts:
row.append((s["title"], f"st:{cid}:{s['code']}"))
if len(row) == 2:
rows.append(row)
row = []
if row:
rows.append(row)
await c.message.answer(t + copy_block, parse_mode="HTML", reply_markup=ib(rows))
await c.answer()
@router.callback_query(F.data.startswith("nt:"))
async def cb_note_ask(c: CallbackQuery, state: FSMContext):
await state.set_state(S.note)
await state.update_data(cid=int(c.data[3:]))
await c.message.answer("Напишіть нотатку:")
await c.answer()
@router.message(S.note, F.text)
async def on_note_save(m: Message, state: FSMContext):
cid = (await state.get_data())["cid"]
await core.hist(cid, f"📝 {m.text}")
await state.clear()
await m.answer("✅ Нотатку додано")
@router.callback_query(F.data.startswith("st:"))
async def cb_change_status(c: CallbackQuery, state: FSMContext):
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
async def on_status_note(m: Message, state: FSMContext):
d = await state.get_data()
await core.set_status(d["cid"], d["code"], note=m.text.strip())
await state.clear()
await m.answer("✅ Статус оновлено, співробітника сповіщено")
@router.message(F.text.in_({"💰 Баланс", "👤 Кабінет"}))
async def on_cabinet(m: Message):
u = await me(m)
if not u:
return
c = await core.cabinet(u)
t = (f"👤 <b>{E(u['name'] or '')}</b> {('🏷 ' + E(u['tags'])) if u['tags'] else ''}\n"
f"Статус: {u['status']} | Ставка: {u['rate'] or 'за товаром'}\n"
f"У роботі: {c['active']} | Успішних: {c['success']} | Всього: {c['total']}\n"
f"🏅 Рейтинг: {c['rank'] or '—'} з {c['team']}\n\n"
f"⏳ В очікуванні: {c['pending']} грн\n"
f"💵 До виплати: {c['due']} грн\n"
f"✅ Виплачено: {c['paid']} грн")
await m.answer(t, parse_mode="HTML", reply_markup=ib([[("💸 Запросити виплату", "pr:req")]]))
@router.callback_query(F.data == "pr:req")
async def cb_pr_req(c: CallbackQuery, state: FSMContext):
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
async def on_pr_details(m: Message, state: FSMContext):
u = await me(m)
amount = (await state.get_data())["amount"]
det = u["details"] if m.text.strip() == "+" and u["details"] else m.text.strip()
await core.q("UPDATE users SET details=? WHERE id=?", (det, u["id"]), commit=True)
rid = await core.q("INSERT INTO payout_requests(staff_id,amount,details,ts) VALUES(?,?,?,?)",
(u["id"], amount, det, core.now()), commit=True)
await state.clear()
await m.answer("✅ Запит на виплату надіслано.")
await core.notify_admins(f"💸 Запит виплати #{rid}\n{E(u['name'] or '')} @{u['username'] or ''}\nСума: {amount} грн\nРеквізити: <code>{E(det)}</code>",
parse_mode="HTML", reply_markup=ib([[("✅ Виплатити", f"pa:ok:{rid}"), ("❌ Відхилити", f"pa:no:{rid}")]]))
@router.callback_query(F.data.startswith("pa:"))
async def cb_pa(c: CallbackQuery, state: FSMContext):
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
async def on_payout_done(m: Message, state: FSMContext):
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
@router.message(F.text == "📦 Промо")
async def on_promo(m: Message):
if not await me(m):
return
ps = await core.q("SELECT * FROM products WHERE hidden=0")
await m.answer("📦 Оберіть товар:", reply_markup=ib([[(f"{p['name']} — {p['price']} грн", f"pm:{p['id']}")] for p in ps]))
@router.callback_query(F.data.startswith("pm:"))
async def cb_promo_card(c: CallbackQuery):
p = await core.q("SELECT * FROM products WHERE id=?", (int(c.data[3:]),), one=True)
t = (f"<b>{E(p['name'])}</b> — {p['price']} грн (виплата {p['payout']} грн, залишок {p['stock']})\n"
f"{E(p['full'] or p['short'])}\n\n"
f"📸 Instagram:\n<code>{E(p['ad_ig'])}</code>\n\n"
f"🎵 TikTok:\n<code>{E(p['ad_tt'])}</code>\n\n"
f"✈️ Telegram:\n<code>{E(p['ad_tg'])}</code>\n\n"
f"<code>{E(p['hashtags'])}</code>")
faq = ("\n\n❓ Скрипти:\n" + "\n".join(f"<b>{E(a.split('|')[0])}</b> → {E('|'.join(a.split('|')[1:]))}"
for a in p["faq"].split("\n") if "|" in a)) if p["faq"] else ""
await c.message.answer(t + faq, parse_mode="HTML")
for md in [x for x in p["media"].split(",") if x]:
kind, _, val = md.partition(":")
try:
await (c.message.answer_photo(val) if kind == "photo" else c.message.answer_video(val) if kind == "video" else c.message.answer_document(val))
except Exception:
pass
await c.answer()
@router.message(F.text == "🧰 Шаблони")
async def on_templates(m: Message):
if not await me(m):
return
ts = await core.q("SELECT * FROM templates")
await m.answer("🧰 Шаблони повідомлень клієнтам:\n\n" + "\n\n".join(f"<b>{E(t['title'])}</b>\n<code>{E(t['body'])}</code>" for t in ts),
parse_mode="HTML")
async def admin_kb():
return ib([
[("👥 Команда", "ad:team"), ("📝 Заявки (виплати)", "ad:pay")],
[("📊 Сьогодні", "ad:s:1"), ("📊 7 днів", "ad:s:7")],
[("📊 30 днів", "ad:s:30"), ("📊 Весь час", "ad:s:0")],
[("📋 Усі клієнти", "ad:cl"), ("🔎 Нові ліди", "ad:new")],
[("📤 Експорт CSV", "ad:csv"), ("💾 Бекап", "ad:bk")],
[("📦 Товари", "ad:prod"), ("❔ Команди", "ad:help")],
])
@router.message(F.text == "🛠 Адмін")
async def on_admin_menu(m: Message):
if await need_admin(m):
await m.answer("🛠 Адмін-панель", reply_markup=await admin_kb())
HELP = """<b>Команди адміна</b>
/add id|@user — додати співробітника
/remove id|@user — видалити (історія лишається)
/freeze, /unfreeze, /ban id|@user
/tag id|@user тег — тег; /group id|@user назва — група
/rate id|@user сума|- — індивідуальна ставка
/bonus id|@user сума [коментар]; /fine id|@user сума [коментар]
/broadcast [група:Назва] текст — розсилка
/addproduct назва|категорія|ціна|виплата|залишок|опис
/setprod id поле значення
/hide id, /show id, /delproduct id, /setstock id N
/media id — фото/відео/файл з підписом /media ID
/addstatus code|назва|active|ttn|success|fail
/addtpl назва|текст; /tpls; /tpl_del id
/find запит — пошук по клієнтах/ТТН/співробітниках
/setting ключ значення — report_time, default_payout, low_stock, auto_backup, remind_days
/stats [днів], /export, /backup, /xlsx [днів]
/log [N]; /whois id|@user; /team_report
/rule_add назва|метрика|поріг|днів|бонус; /rules; /rule_del id; /rule_run
/staffrate id|@user id_товару сума|-; /staffrates id|@user
/mass_status код id1,id2; /reassign id_клієнта id|@user; /delclient id
/stale; /remind_run
/restore — файл backup.db з підписом /restore
/import — CSV з підписом /import
Для всіх: /plan, /top"""
async def target_user(m: Message, parts_idx=1):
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
async def set_state_cmd(m: Message, status: str, text: str):
if not await need_admin(m):
return
u, _ = await target_user(m)
if u:
await core.q("UPDATE users SET status=? WHERE id=?", (status, u["id"]), commit=True)
await core.notify(u["tg_id"], text)
await m.answer(f"✅ {u['name'] or u['username'] or u['tg_id']}: {status}")
@router.message(Command("remove"))
async def c_rem(m: Message): await set_state_cmd(m, "removed", "Вас видалено з команди.")
@router.message(Command("freeze"))
async def c_frz(m: Message): await set_state_cmd(m, "frozen", "❄️ Ваш акаунт тимчасово заморожено.")
@router.message(Command("unfreeze"))
async def c_unfrz(m: Message): await set_state_cmd(m, "active", "✅ Акаунт розморожено.")
@router.message(Command("ban"))
async def c_ban(m: Message): await set_state_cmd(m, "banned", "⛔ Вас заблоковано.")
@router.message(Command("tag"))
async def cmd_tag(m: Message):
if await need_admin(m):
u, p = await target_user(m)
if u and len(p) > 2:
tags = ",".join(sorted(set([x for x in u["tags"].split(",") if x] + [p[2]])))
await core.q("UPDATE users SET tags=? WHERE id=?", (tags, u["id"]), commit=True)
await m.answer("✅ " + tags)
@router.message(Command("group"))
async def cmd_group(m: Message):
if await need_admin(m):
u, p = await target_user(m)
if u and len(p) > 2:
await core.q("UPDATE users SET grp=? WHERE id=?", (p[2], u["id"]), commit=True)
await m.answer("✅ Група: " + p[2])
@router.message(Command("rate"))
async def cmd_rate(m: Message):
if await need_admin(m):
u, p = await target_user(m)
if u and len(p) > 2:
await core.q("UPDATE users SET rate=? WHERE id=?", (None if p[2] == "-" else int(p[2]), u["id"]), commit=True)
await m.answer("✅ Ставку оновлено (діє на нові заявки)")
async def money_cmd(m: Message, sign: int, kind: str):
if await need_admin(m):
u, p = await target_user(m)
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
pid = await core.q("INSERT INTO products(name,category,price,payout,stock,short) VALUES(?,?,?,?,?,?)",
(f[0], f[1], int(f[2]), int(f[3]), int(f[4]), f[5] if len(f) > 5 else ""), commit=True)
await m.answer(f"✅ Товар #{pid} додано.")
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
if cmd == "hide":
await core.q("UPDATE products SET hidden=1 WHERE id=?", (pid,), commit=True)
elif cmd == "show":
await core.q("UPDATE products SET hidden=0 WHERE id=?", (pid,), commit=True)
elif cmd == "delproduct":
await core.q("DELETE FROM products WHERE id=?", (pid,), commit=True)
else:
await core.q("UPDATE products SET stock=? WHERE id=?", (int(p[2]), pid), commit=True)
await core.low_stock(pid)
await m.answer("✅ Готово")
@router.message(Command("media"))
async def cmd_media(m: Message):
if await need_admin(m):
await m.answer("Надішліть фото, відео або файл з підписом /media ID")
@router.message(F.video | F.document, F.caption.startswith("/media"))
async def on_media_file(m: Message):
if not await need_admin(m):
return
parts = m.caption.split()
if len(parts) < 2 or not parts[1].isdigit():
return
pid = int(parts[1])
kind, fid = ("video", m.video.file_id) if m.video else ("doc", m.document.file_id)
p = await core.q("SELECT media FROM products WHERE id=?", (pid,), one=True)
if p:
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
@router.message(Command("tpls"))
async def cmd_tpls(m: Message):
if await need_admin(m):
ts = await core.q("SELECT * FROM templates")
await m.answer("\n".join(f"#{t['id']} {t['title']}" for t in ts) or "Порожньо")
@router.message(Command("tpl_del"))
async def cmd_tpl_del(m: Message):
if await need_admin(m):
p = m.text.split()
if len(p) > 1 and p[1].isdigit():
await core.q("DELETE FROM templates WHERE id=?", (int(p[1]),), commit=True)
await m.answer("✅ Видалено")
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
WHERE (c.username LIKE ? OR c.phone LIKE ? OR c.fio LIKE ? OR c.ttn LIKE ? OR p.name LIKE ?)""" +
("" if u["role"] == "admin" else f" AND c.staff_id={int(u['id'])}") + " LIMIT 15", (s,) * 5)
await m.answer(f"Знайдено клієнтів: {len(cl)}", reply_markup=list_kb(cl) if cl else None)
if u["role"] == "admin":
us = await core.q("SELECT * FROM users WHERE name LIKE ? OR username LIKE ?", (s, s))
if us:
await m.answer("👥 " + "\n".join(f"{x['name']} @{x['username']} ({x['tg_id']}) {x['status']}" for x in us))
@router.message(Command("stats"))
async def cmd_stats(m: Message):
if await need_admin(m):
p = m.text.split()
d = int(p[1]) if len(p) > 1 and p[1].isdigit() else 7
await m.answer(core.stats_text(await core.stats(d), f"За {d} дн." if d else "За весь час"))
@router.message(Command("export"))
async def cmd_export(m: Message):
if await need_admin(m):
await m.answer_document(BufferedInputFile(await core.export_csv(), "clients.csv"))
@router.message(Command("backup"))
async def cmd_backup(m: Message):
if await need_admin(m):
await m.answer_document(FSInputFile(core.backup()), caption="💾 Бекап бази")
@router.message(Command("xlsx"))
async def cmd_xlsx(m: Message):
if await need_admin(m):
from . import xlsx_export
p = m.text.split()
days = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
await m.answer_document(BufferedInputFile(await xlsx_export.build(days), "rkify_report.xlsx"), caption="📊 Excel-звіт")
@router.message(Command("log"))
async def cmd_log(m: Message):
if await need_admin(m):
parts = m.text.split()
n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 20
rows = await core.q("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(n, 60),))
if not rows:
return await m.answer("Журнал порожній.")
text = "\n".join(f"{r['ts'][5:16]} [{r['actor']}] {r['action']}: {r['detail']}" for r in rows)
await m.answer("<pre>" + E(text[:3800]) + "</pre>", parse_mode="HTML")
@router.message(Command("rule_add"))
async def cmd_rule_add(m: Message):
if not await need_admin(m):
return
from . import bonus_rules
f = [x.strip() for x in m.text.partition(" ")[2].split("|")]
if len(f) != 5:
return await m.answer("Формат: /rule_add назва|метрика(success|clients)|поріг|днів|бонус")
try:
rid = await bonus_rules.add_rule(f[0], f[1], int(f[2]), int(f[3]), int(f[4]))
except ValueError as e:
return await m.answer(f"⚠️ {e}")
await m.answer(f"✅ Правило #{rid} створено.")
@router.message(Command("rules"))
async def cmd_rules(m: Message):
if not await me(m):
return
from . import bonus_rules
rules = await bonus_rules.list_rules(only_active=False)
if not rules:
return await m.answer("Правил ще немає.")
lines = [f"#{r['id']} {r['title']} — {r['threshold']} {bonus_rules.METRICS[r['metric']]} за {r['days']} дн. → +{r['bonus']} грн"
+ ("" if r["active"] else " (вимкнено)") for r in rules]
await m.answer("🎯 Правила бонусів:\n" + "\n".join(lines))
@router.message(Command("rule_del"))
async def cmd_rule_del(m: Message):
if await need_admin(m):
from . import bonus_rules
p = m.text.split()
if len(p) > 1 and p[1].isdigit():
await bonus_rules.delete_rule(int(p[1]))
await m.answer("✅ Видалено")
@router.message(Command("rule_run"))
async def cmd_rule_run(m: Message):
if await need_admin(m):
from . import bonus_rules
awards = await bonus_rules.evaluate()
await m.answer(f"Перевірено правила. Видано бонусів: {len(awards)}")
@router.message(Command("plan"))
async def cmd_plan(m: Message):
u = await me(m)
if u:
from . import bonus_rules
await m.answer("🎯 Ваш прогрес:\n\n" + bonus_rules.format_progress(await bonus_rules.progress(u["id"])))
@router.message(Command("top"))
async def cmd_top(m: Message):
if not await me(m):
return
s = await core.stats(7)
if not s["top_staff"]:
return await m.answer("За 7 днів ще немає продажів.")
medals = ["🥇", "🥈", "🥉"]
lines = [f"{medals[i] if i < 3 else str(i + 1) + '.'} {r['name'] or '@' + (r['username'] or '')} — {r['n']}"
for i, r in enumerate(s["top_staff"])]
await m.answer("🏆 Топ тижня:\n" + "\n".join(lines))
@router.message(Command("staffrate"))
async def cmd_staffrate(m: Message):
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
await core.q("INSERT OR REPLACE INTO staff_rates VALUES(?,?,?)", (u["id"], pid, int(p[3])), commit=True)
await m.answer("✅ Ставку збережено")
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
rows = await core.q("SELECT sr.rate,pr.name FROM staff_rates sr JOIN products pr ON pr.id=sr.product_id WHERE sr.staff_id=?", (u["id"],))
await m.answer(f"Ставки {u['name'] or u['username']}:\n" + ("\n".join(f"• {r['name']}: {r['rate']} грн" for r in rows) or "Індивідуальних немає"))
@router.message(Command("mass_status"))
async def cmd_mass_status(m: Message):
if not await need_admin(m):
return
p = m.text.split()
if len(p) < 3:
return await m.answer("/mass_status код 12,15,18")
ok = bad = 0
for raw in p[2].split(","):
if raw.strip().isdigit() and await core.set_status(int(raw), p[1], by="масово"):
ok += 1
else:
bad += 1
await m.answer(f"✅ Оновлено: {ok}, не вдалося: {bad}")
@router.message(Command("reassign"))
async def cmd_reassign(m: Message):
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
await core.notify(u["tg_id"], f"📥 Вам передано клієнта #{c['id']}")
await m.answer("✅ Передано")
@router.message(Command("delclient"))
async def cmd_delclient(m: Message):
if await need_admin(m):
p = m.text.split()
if len(p) > 1 and p[1].isdigit():
await core.set_status(int(p[1]), "cancel", by="адмін", note="скасовано адміном")
await m.answer("✅ Клієнта переведено в «Скасовано»")
@router.message(Command("stale"))
async def cmd_stale(m: Message):
if await need_admin(m):
from . import reminders
stale, _ = await reminders.stale_leads()
if not stale:
return await m.answer("Усі ліди в русі 👍")
await m.answer(f"⏰ Без руху понад 24 год: {len(stale)}\n" +
"\n".join(f"#{c['id']} {c['fio'] or c['username'] or c['phone']} — {c['sname'] or ''}" for c in stale[:30]))
@router.message(Command("remind_run"))
async def cmd_remind_run(m: Message):
if await need_admin(m):
from . import reminders
r = await reminders.run_all()
await m.answer(f"Нагадувань: посилки {r['parcels']}, ліди {r['stale']}")
@router.message(Command("team_report"))
async def cmd_team_report(m: Message):
if not await need_admin(m):
return
lines = []
for u in await core.q("SELECT * FROM users WHERE status='active' AND role!='admin'"):
c = await core.cabinet(u)
lines.append(f"{u['name'] or '@' + (u['username'] or '')}: у роботі {c['active']}, успішних {c['success']}, до виплати {c['due']} грн")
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
await m.answer(f"{u['name']} @{u['username']} [{u['tg_id']}] {u['role']}/{u['status']}\n"
f"Теги: {u['tags'] or '—'} · Група: {u['grp'] or '—'} · Ставка: {u['rate'] or '—'}\n"
f"У роботі {c['active']} · успішних {c['success']} · рейтинг {c['rank'] or '—'}/{c['team']}\n"
f"Очікує {c['pending']} · До виплати {c['due']} · Виплачено {c['paid']}")
@router.message(F.document, F.caption.startswith("/import"))
async def on_import_csv(m: Message):
admin = await need_admin(m)
if not admin:
return
import csv, io
buf = io.BytesIO()
await m.bot.download(m.document, destination=buf)
reader = csv.DictReader(io.StringIO(buf.getvalue().decode("utf-8-sig")))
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
@router.message(F.document, F.caption.startswith("/restore"))
async def on_restore_db(m: Message):
if not await need_admin(m):
return
import io, sqlite3
buf = io.BytesIO()
await m.bot.download(m.document, destination=buf)
data = buf.getvalue()
if not data.startswith(b"SQLite format 3"):
return await m.answer("⚠️ Це не файл бази SQLite.")
tmp = core.DB + ".restore"
with open(tmp, "wb") as f:
f.write(data)
try:
con = sqlite3.connect(tmp)
n = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
con.close()
except sqlite3.Error:
os.remove(tmp)
return await m.answer("⚠️ Файл бази пошкоджений.")
os.replace(tmp, core.DB)
for ext in ("-wal", "-shm"):
if os.path.exists(core.DB + ext):
os.remove(core.DB + ext)
await core.init()
await core.audit(m.from_user.id, "restore", f"users={n}")
await m.answer(f"✅ Базу відновлено. Користувачів у ній: {n}")
@router.callback_query(F.data.startswith("ad:"))
async def cb_admin(c: CallbackQuery):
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
await msg.answer(f"💸 #{r['id']} {r['name']} — {r['amount']} грн\n{r['details']}",
reply_markup=ib([[("✅ Виплатити", f"pa:ok:{r['id']}"), ("❌", f"pa:no:{r['id']}")]]))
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
@router.message(F.text & ~F.text.startswith("/"))
async def on_free_text(m: Message, state: FSMContext):
u = await me(m)
if not u:
return await m.answer("Натисніть /start")
if not await quick_capture(m, state, m.text, (await state.get_data()).get("files", [])):
await m.answer("Не знайшов @username чи телефон. Натисніть «➕ Новий клієнт» або надішліть дані повністю.")
