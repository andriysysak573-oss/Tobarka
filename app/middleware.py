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
```[span_1](start_span)[span_1](end_span)

Вставляй цей код, тисни **Commit changes...** і напиши, коли зробиш — дам код для `app/core.py`.
