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
