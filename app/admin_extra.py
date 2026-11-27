"""Додаткові зручні команди для адміна."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from . import core
router = Router()
async def _is_admin(m: Message) -> bool:
u = await core.q("SELECT * FROM users WHERE tg_id=?", (m.from_user.id,), one=True)
return bool(u and u["status"] == "active" and u["role"] == "admin")
@router.message(Command("pending"))
async def cmd_pending(m: Message):
if not await _is_admin(m):
return
rows = await core.q("SELECT * FROM users WHERE status='pending' ORDER BY id")
if not rows:
return await m.answer("Заявок на вступ немає.")
lines = [f"#{r['id']} {r['name'] or '—'} @{r['username'] or '—'} (TG: {r['tg_id']})" for r in rows]
await m.answer("⏳ Очікують схвалення:\n" + "\n".join(lines))
@router.message(Command("lowstock"))
async def cmd_lowstock(m: Message):
if not await _is_admin(m):
return
limit = int(await core.setting("low_stock") or 5)
rows = await core.q("SELECT * FROM products WHERE hidden=0 AND stock<=? ORDER BY stock ASC", (limit,))
if not rows:
return await m.answer(f"Усіх товарів більше ніж {limit} шт. 👍")
lines = [f"• #{p['id']} {p['name']}: залишок {p['stock']} шт." for p in rows]
await m.answer("⚠️ Малий залишок:\n" + "\n".join(lines))
@router.message(Command("payouts"))
async def cmd_payouts(m: Message):
if not await _is_admin(m):
return
rows = await core.q("""SELECT pr.*, u.name, u.username
FROM payout_requests pr JOIN users u ON u.id=pr.staff_id
WHERE pr.status='new' ORDER BY pr.id""")
if not rows:
return await m.answer("Нових запитів на виплату немає.")
lines = [f"#{r['id']} {r['name'] or '@' + (r['username'] or '')}: {r['amount']} грн ({r['details']})" for r in rows]
await m.answer("💸 Нові запити на виплату:\n" + "\n".join(lines))
