RKIFY SHOP — Telegram-бот + Mini App для команди продажів
Один процес запускає Telegram-бота (⁠aiogram⁠ 3), REST API (⁠FastAPI⁠) та Mini App (⁠webapp/index.html⁠).
Запуск локально
1. Створити та активувати віртуальне середовище:
⁠python -m venv venv && source venv/bin/activate⁠ (Windows: ⁠venv\Scripts\activate⁠)
2. Встановити залежності:
⁠pip install -r requirements.txt⁠
3. Створити ⁠.env⁠ та заповнити змінні:
￼ ⁠BOT_TOKEN⁠ — токен бота з ⁠@BotFather⁠
￼ ⁠ADMIN_IDS⁠ — ваш Telegram ID (через кому, якщо кілька)
￼ ⁠WEBAPP_URL⁠ — публічна HTTPS-адреса сервера
￼ ⁠DB_PATH⁠ — шлях до бази SQLite (за замовчуванням ⁠data/shop.db⁠)
4. Запустити сервіс:
⁠python main.py⁠
Розгортання на Render
￼ Build Command: ⁠pip install -r requirements.txt⁠
￼ Start Command: ⁠python main.py⁠
￼ Health Check Path: ⁠/api/health⁠
￼ Environment Variables: ⁠BOT_TOKEN⁠, ⁠ADMIN_IDS⁠, ⁠WEBAPP_URL⁠, ⁠DB_PATH⁠
Структура проєкту
￼ ⁠main.py⁠ — точка входу, запуск бота, FastAPI, планувальника звітів і бекапів
￼ ⁠app/core.py⁠ — робота з БД, парсинг даних, антидубль, баланс, статистика, експорт
￼ ⁠app/bot.py⁠ — основні обробники команд і кнопок у Telegram
￼ ⁠app/admin_extra.py⁠ — додаткові адмін-команди
￼ ⁠app/api.py⁠ — основний API для Mini App з перевіркою ⁠initData⁠
￼ ⁠app/api_extra.py⁠ — додаткові ендпоінти API для Mini App
￼ ⁠app/bonus_rules.py⁠ — правила бонусів та прогрес за планами
￼ ⁠app/reminders.py⁠ — нагадування про посилки та завислі ліди
￼ ⁠app/xlsx_export.py⁠ — генерація Excel-звітів (⁠.xlsx⁠) та CSV
￼ ⁠app/middleware.py⁠ — антифлуд та логування помилок
￼ ⁠webapp/index.html⁠ та ⁠webapp/extra.js⁠ — клієнтська частина Mini App
