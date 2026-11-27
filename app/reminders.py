"""Нагадування про посилки на пошті та «завислі» ліди."""
from datetime import datetime, timedelta
from . import core
async def stale_leads(hours: int = 24):
cutoff = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
rows = await core.q(
"""SELECT c.*, u.name sname, u.username suser, u.tg_id stg, s.title stitle
FROM clients c
JOIN statuses s ON s.code=c.status
LEFT JOIN users u ON u.id=c.staff_id
WHERE s.kind='active' AND c.created<=?
ORDER BY c.id ASC""",
(cutoff,),
)
return rows, cutoff
async def remind_stale_leads(hours: int = 24) -> int:
rows, _ = await stale_leads(hours=hours)
sent = 0
for c in rows:
already = await core.q(
"SELECT 1 FROM reminders_sent WHERE client_id=? AND kind='stale'",
(c["id"],),
one=True,
)
if already:
continue
if c.get("stg"):
who = c.get("fio") or c.get("username") or c.get("phone") or f"#{c['id']}"
await core.notify(
c["stg"],
f"⏰ Клієнт #{c['id']} ({who}) у статусі «{c['stitle']}» вже понад {hours} год. Не забудьте опрацювати!",
)
await core.q(
"INSERT OR IGNORE INTO reminders_sent(client_id,kind,ts) VALUES(?,?,?)",
(c["id"], "stale", core.now()),
commit=True,
)
sent += 1
return sent
async def remind_parcels() -> int:
days = int(await core.setting("remind_days") or 3)
cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
rows = await core.q(
"""SELECT c.*, u.tg_id stg
FROM clients c
LEFT JOIN users u ON u.id=c.staff_id
WHERE c.status IN ('sent','arrived') AND c.created<=?""",
(cutoff,),
)
sent = 0
for c in rows:
already = await core.q(
"SELECT 1 FROM reminders_sent WHERE client_id=? AND kind='parcel'",
(c["id"],),
one=True,
)
if already:
continue
who = c.get("fio") or c.get("username") or c.get("phone") or f"#{c['id']}"
if c.get("stg"):
await core.notify(
c["stg"],
f"📬 Посилка по клієнту #{c['id']} ({who}, ТТН {c.get('ttn') or '—'}) очікує вже {days}+ дн. Нагадайте клієнту забрати.",
)
await core.q(
"INSERT OR IGNORE INTO reminders_sent(client_id,kind,ts) VALUES(?,?,?)",
(c["id"], "parcel", core.now()),
commit=True,
)
sent += 1
return sent
async def run_all() -> dict:
parcels = await remind_parcels()
stale = await remind_stale_leads(hours=24)
return {"parcels": parcels, "stale": stale}
