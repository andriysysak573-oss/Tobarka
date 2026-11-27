"""Автоматичні бонуси за планами продажів / залучених клієнтів."""
from datetime import datetime, timedelta
from . import core
METRICS = {
"success": "успішних продажів",
"clients": "доданих клієнтів",
}
async def add_rule(title: str, metric: str, threshold: int, days: int, bonus: int) -> int:
if metric not in METRICS:
raise ValueError(f"Невідома метрика '{metric}'. Доступні: {', '.join(METRICS)}")
if threshold <= 0 or days <= 0 or bonus <= 0:
raise ValueError("Поріг, дні та бонус мають бути додатними числами.")
rid = await core.q(
"INSERT INTO rules(title,metric,threshold,days,bonus,active) VALUES(?,?,?,?,?,1)",
(title.strip(), metric, int(threshold), int(days), int(bonus)),
commit=True,
)
await core.audit("admin", "rule_add", f"#{rid} {title} {threshold}/{days}d=+{bonus}")
return rid
async def list_rules(only_active: bool = True):
sql = "SELECT * FROM rules" + (" WHERE active=1" if only_active else "") + " ORDER BY id"
return await core.q(sql)
async def delete_rule(rule_id: int):
await core.q("UPDATE rules SET active=0 WHERE id=?", (rule_id,), commit=True)
await core.audit("admin", "rule_del", f"#{rule_id}")
async def _metric_count(staff_id: int, metric: str, since_str: str) -> int:
if metric == "success":
row = await core.q(
"SELECT COUNT() n FROM clients WHERE staff_id=? AND status='done' AND created>=?",
(staff_id, since_str),
one=True,
)
else:
row = await core.q(
"SELECT COUNT() n FROM clients WHERE staff_id=? AND created>=?",
(staff_id, since_str),
one=True,
)
return int(row["n"]) if row else 0
def _current_bucket(days: int) -> int:
epoch = datetime(2024, 1, 1)
delta_days = max(0, (datetime.now() - epoch).days)
return delta_days // max(1, days)
async def evaluate() -> list[dict]:
"""Перевіряє активні правила для активних співробітників і нараховує бонуси."""
rules = await list_rules(only_active=True)
if not rules:
return []
staff = await core.q("SELECT * FROM users WHERE status='active'")
awarded = []
now_dt = datetime.now()
for r in rules:
since_str = (now_dt - timedelta(days=r["days"])).strftime("%Y-%m-%d %H:%M:%S")
bucket = _current_bucket(r["days"])
for u in staff:
already = await core.q(
"SELECT 1 FROM rule_awards WHERE rule_id=? AND staff_id=? AND bucket=?",
(r["id"], u["id"], bucket),
one=True,
)
if already:
continue
cnt = await _metric_count(u["id"], r["metric"], since_str)
if cnt >= r["threshold"]:
await core.q(
"INSERT INTO rule_awards(rule_id,staff_id,bucket,ts) VALUES(?,?,?,?)",
(r["id"], u["id"], bucket, core.now()),
commit=True,
)
await core.add_ledger(
u["id"],
r["bonus"],
"bonus",
f"План «{r['title']}» ({cnt}/{r['threshold']})",
)
await core.notify(
u["tg_id"],
f"🏆 Ви виконали план «{r['title']}» ({cnt}/{r['threshold']}) та отримали бонус +{r['bonus']} грн!",
)
awarded.append({"rule": r["title"], "staff_id": u["id"], "bonus": r["bonus"]})
return awarded
async def progress(staff_id: int) -> list[dict]:
rules = await list_rules(only_active=True)
now_dt = datetime.now()
out = []
for r in rules:
since_str = (now_dt - timedelta(days=r["days"])).strftime("%Y-%m-%d %H:%M:%S")
cnt = await _metric_count(staff_id, r["metric"], since_str)
out.append({
"id": r["id"],
"title": r["title"],
"metric": r["metric"],
"metric_label": METRICS.get(r["metric"], r["metric"]),
"current": cnt,
"threshold": r["threshold"],
"days": r["days"],
"bonus": r["bonus"],
"pct": min(100, int(cnt * 100 / r["threshold"])) if r["threshold"] else 100,
})
return out
def format_progress(items: list[dict]) -> str:
if not items:
return "Активних планів бонусів наразі немає."
lines = []
for it in items:
bar_len = 10
filled = min(bar_len, it["pct"] * bar_len // 100)
bar = "▓" * filled + "░" * (bar_len - filled)
lines.append(
f"• <b>{it['title']}</b> (+{it['bonus']} грн за {it['days']} дн.)\n"
f"  [{bar}] {it['current']}/{it['threshold']} {it['metric_label']} ({it['pct']}%)"
)
return "\n".join(lines)
