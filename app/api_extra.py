"""Додаткові REST-ендпоінти для Mini App."""
from fastapi import APIRouter, Request, HTTPException
from . import core, bonus_rules
from .api import auth_user
router = APIRouter(prefix="/api")
@router.get("/plan")
async def api_plan(req: Request):
u = await auth_user(req)
return {"items": await bonus_rules.progress(u["id"])}
@router.get("/top")
async def api_top(req: Request):
await auth_user(req)
s = await core.stats(7)
return {"top_staff": s["top_staff"], "top_products": s["top_products"]}
@router.get("/templates")
async def api_templates(req: Request):
await auth_user(req)
return await core.q("SELECT * FROM templates ORDER BY id")
@router.post("/admin/status")
async def api_admin_status(req: Request):
u = await auth_user(req)
if u["role"] != "admin":
raise HTTPException(403, "Admin only")
body = await req.json()
cid = int(body.get("client_id", 0))
code = (body.get("status") or "").strip()
note = (body.get("note") or "").strip()
c = await core.set_status(cid, code, by=f"webapp:{u['tg_id']}", note=note)
if not c:
raise HTTPException(404, "Client or status not found")
return {"ok": True}
@router.post("/admin/broadcast")
async def api_admin_broadcast(req: Request):
u = await auth_user(req)
if u["role"] != "admin":
raise HTTPException(403, "Admin only")
body = await req.json()
text = (body.get("text") or "").strip()
grp = (body.get("group") or "").strip() or None
if not text:
raise HTTPException(400, "Empty text")
us = await core.q("SELECT * FROM users WHERE status='active' AND tg_id IS NOT NULL" + (" AND grp=?" if grp else ""), (grp,) if grp else ())
for member in us:
await core.notify(member["tg_id"], "📢 " + text)
return {"ok": True, "sent": len(us)}
@router.get("/admin/stats")
async def api_admin_stats(req: Request, days: int = 7):
u = await auth_user(req)
if u["role"] != "admin":
raise HTTPException(403, "Admin only")
return await core.stats(days)
@router.get("/admin/audit")
async def api_admin_audit(req: Request, limit: int = 30):
u = await auth_user(req)
if u["role"] != "admin":
raise HTTPException(403, "Admin only")
return await core.q("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 100),))
