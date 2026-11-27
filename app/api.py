import hmac, hashlib, json, os, time
from urllib.parse import parse_qsl
from fastapi import APIRouter, Request, HTTPException
from . import core
router = APIRouter(prefix="/api")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()]
def check_init_data(init_data: str) -> dict:
if not init_data:
raise HTTPException(401, "Missing initData")
if os.getenv("DEV_ALLOW_INSECURE") == "1" and init_data.startswith("dev:"):
try:
uid = int(init_data.split(":", 1)[1])
return {"id": uid, "first_name": "Dev", "username": "devuser"}
except Exception:
pass
if not BOT_TOKEN:
raise HTTPException(500, "BOT_TOKEN not configured")
vals = dict(parse_qsl(init_data, keep_blank_values=True))
received_hash = vals.pop("hash", "")
if not received_hash:
raise HTTPException(401, "Missing hash")
auth_date = int(vals.get("auth_date", "0") or "0")
if auth_date and abs(time.time() - auth_date) > 86400 * 7:
raise HTTPException(401, "initData expired")
check_string = "\n".join(f"{k}={v}" for k, v in sorted(vals.items()))
secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
computed_hash = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
if not hmac.compare_digest(computed_hash, received_hash):
raise HTTPException(401, "Invalid signature")
raw_user = vals.get("user", "{}")
return json.loads(raw_user)
async def auth_user(req: Request):
init_data = req.headers.get("X-Init-Data", "")
tg_user = check_init_data(init_data)
class _TG:
id = int(tg_user["id"])
username = tg_user.get("username", "")
first_name = tg_user.get("first_name", "")
last_name = tg_user.get("last_name", "")
u = await core.start_user(_TG(), ADMIN_IDS)
if not u or u["status"] != "active":
raise HTTPException(403, "Access denied")
return u
@router.get("/health")
async def health():
return {"ok": True}
@router.get("/me")
async def me(req: Request):
u = await auth_user(req)
cab = await core.cabinet(u)
return {"user": u, "cabinet": cab}
@router.get("/products")
async def products(req: Request):
await auth_user(req)
return await core.q("SELECT * FROM products WHERE hidden=0 ORDER BY id")
@router.get("/clients")
async def clients(req: Request):
u = await auth_user(req)
if u["role"] == "admin":
return await core.q("""SELECT c., p.name pname, u.name sname
FROM clients c LEFT JOIN products p ON p.id=c.product_id
LEFT JOIN users u ON u.id=c.staff_id ORDER BY c.id DESC LIMIT 100""")
return await core.q("""SELECT c., p.name pname, u.name sname
FROM clients c LEFT JOIN products p ON p.id=c.product_id
LEFT JOIN users u ON u.id=c.staff_id WHERE c.staff_id=? ORDER BY c.id DESC LIMIT 100""", (u["id"],))
@router.post("/clients")
async def create_client_api(req: Request):
u = await auth_user(req)
body = await req.json()
d = {
"fio": (body.get("fio") or "").strip(),
"phone": core.normphone(body.get("phone") or ""),
"username": (body.get("username") or "").strip().lstrip("@").lower(),
"city": (body.get("city") or "").strip(),
"branch": (body.get("branch") or "").strip(),
"color": (body.get("color") or "").strip(),
"product_id": body.get("product_id"),
}
if not d["phone"] and not d["username"]:
raise HTTPException(400, "Вкажіть телефон або @username")
cid = await core.create_client(u, d)
return {"ok": True, "id": cid}
@router.post("/payout_request")
async def payout_request(req: Request):
u = await auth_user(req)
body = await req.json()
b = await core.balance(u["id"])
if b["due"] <= 0:
raise HTTPException(400, "Немає коштів до виплати")
det = (body.get("details") or u["details"] or "").strip()
if not det:
raise HTTPException(400, "Вкажіть реквізити")
await core.q("UPDATE users SET details=? WHERE id=?", (det, u["id"]), commit=True)
rid = await core.q("INSERT INTO payout_requests(staff_id,amount,details,ts) VALUES(?,?,?,?)",
(u["id"], b["due"], det, core.now()), commit=True)
await core.notify_admins(f"💸 Запит виплати #{rid} через Mini App від {u['name'] or u['username']}: {b['due']} грн")
return {"ok": True, "id": rid, "amount": b["due"]}
