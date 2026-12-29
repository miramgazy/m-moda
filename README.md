# MEDINA MODA (MMODA) v2 — Интернет-магазин и каталог одежды

Автономный продакшен-готовый интернет-магазин и каталог одежды **MEDINA MODA (MMODA)** на стеке **Django 5 + DRF + Unfold + Vue 3 + Tailwind CSS + PostgreSQL 16**.

- Интерфейс на русском языке, валюта — тенге (`₸`, KZT), продакшен-домен — `catalog.medinamoda.kz`.
- Публичный каталог для всех гостей с отображением наличия, бейджем **«Нет в наличии»** при `stock_quantity <= 0` и фильтрами.
- Авторизация через **Telegram-бота** (передача собственного контакта `request_contact`) + вебонбординг для новых клиентов.
- Атомарная проверка и списание остатков (`transaction.atomic()` + `select_for_update()`) при оформлении заказа.
- Уведомления о новых заказах клиенту и менеджеру(ам) в Telegram.
- Отдельная защищённая страница настройки бота на фронтенде (`/admin/telegram`) и полная Django Admin (`/admin/`).
- Собственный контейнер **PostgreSQL 16** с постоянным томом и внешним портом для подключения из DBeaver / pgAdmin / внешних сервисов.

---

## 1. Быстрый старт (Docker Compose)

1. Скопируйте файл переменных окружения и задайте надёжные пароли/секреты:

```bash
cp .env.example .env
```

2. Запустите PostgreSQL, Django Backend и Nginx + Vue Frontend:

```bash
docker compose up --build -d
```

> Если вы используете Telegram-бота в режиме **Long Polling** (например, локально без HTTPS), запустите с профилем `polling`:
>
> ```bash
> docker compose --profile polling up --build -d
> ```

3. Создайте суперпользователя Django для входа в `/admin/` и `/admin/telegram`:

```bash
docker compose exec backend python manage.py createsuperuser
```

4. Загрузите стандартные тарифы доставки (и опционально тестовые категории/товары, включая товар с `stock_quantity=0` для проверки бейджа «Нет в наличии»):

```bash
# Только тарифы доставки
docker compose exec backend python manage.py seed_initial_data

# Тарифы + тестовые категории и товары
docker compose exec backend python manage.py seed_initial_data --with-samples
```

5. Откройте в браузере (единая точка входа через Nginx, порт `8080` — отдельные порты для бэкенда не требуются):
- **Каталог магазина**: `http://localhost:8080/`
- **Панель администратора (Telegram-бот, админы, агенты печати)**: `http://localhost:8080/admin/telegram` (или `http://localhost:8080/admin`)
- **Django Admin (Unfold — товары, категории, заказы)**: `http://localhost:8080/administrator/`
- **Healthcheck API**: `http://localhost:8080/api/health/`

---

## 2. Настройка Telegram-бота

1. Создайте бота в Telegram через `@BotFather` и скопируйте `HTTP API Token`.
2. Откройте страницу **`/admin/telegram`** и войдите под учётной записью администратора Django (`is_staff=True`).
3. Введите:
   - **Токен бота**
   - **Username бота** (можно оставить пустым — определится автоматически через `getMe`)
   - **Режим работы**:
     - `polling` — для локальной разработки (требует запущенного сервиса `bot` с `--profile polling` или `python manage.py run_telegram_bot`)
     - `webhook` — для продакшена с HTTPS (`public_base_url`, например `https://catalog.medinamoda.kz`); webhook установится автоматически на `https://catalog.medinamoda.kz/api/telegram/webhook/`
   - **Chat ID менеджеров**: напишите боту команду `/myid`, скопируйте полученный ID и вставьте в поле (можно несколько через запятую).
4. Нажмите **«Сохранить и подключить бота»**, затем **«Проверить и отправить тест»**.

Эти же настройки доступны в Django Admin: `/administrator/telegram_bot/telegrambotsettings/`.

---

## 3. Внешнее подключение к PostgreSQL 16 (DBeaver, pgAdmin, аналитика)

Контейнер `postgres` (`postgres:16-alpine`) пробрасывает порт наружу через `${POSTGRES_EXTERNAL_PORT:-5432}:5432` и хранит данные в постоянном volume `postgres_data`.

Параметры подключения:
- **Host**: `localhost` (локально) или IP/домен вашего VPS
- **Port**: значение `POSTGRES_EXTERNAL_PORT` (по умолчанию `5432`)
- **Database**: значение `POSTGRES_DB` (по умолчанию `mmoda`)
- **User**: значение `POSTGRES_USER` (по умолчанию `mmoda`)
- **Password**: значение `POSTGRES_PASSWORD`

### Рекомендации по безопасности для VPS
- Обязательно используйте длинный случайный `POSTGRES_PASSWORD` (минимум 24 символа).
- Ограничьте доступ к порту `5432` (или выбранному нестандартному `POSTGRES_EXTERNAL_PORT`) в файрволе сервера (`ufw` / Cloud Security Group) **только с доверенных IP-адресов**:
  ```bash
  sudo ufw allow from <ВАШ_IP> to any port 5432 proto tcp
  sudo ufw deny 5432/tcp
  ```
- При необходимости используйте SSH-туннель (`ssh -L 5432:127.0.0.1:5432 user@server`) вместо открытия порта на `0.0.0.0`.

---

## 4. Деплой в Coolify (`catalog.medinamoda.kz`)

1. Создайте в Coolify ресурс типа **Docker Compose** из вашего Git-репозитория и укажите файл **`docker-compose.coolify.yml`**.
2. В разделе **Environment Variables** задайте:
   - `POSTGRES_DB=mmoda`
   - `POSTGRES_USER=mmoda`
   - `POSTGRES_PASSWORD=<надёжный_пароль>`
   - `POSTGRES_EXTERNAL_PORT=5432`
   - `DJANGO_SECRET_KEY=<случайная_строка_50+_символов>`
   - `DJANGO_ALLOWED_HOSTS=catalog.medinamoda.kz,backend,localhost`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://catalog.medinamoda.kz`
   - `CORS_ALLOWED_ORIGINS=https://catalog.medinamoda.kz`
   - `DJANGO_SUPERUSER_USERNAME=miramgazy` *(опционально: автосоздание суперадмина при первом старте)*
   - `DJANGO_SUPERUSER_EMAIL=miramgazy@medinamoda.kz`
   - `DJANGO_SUPERUSER_PASSWORD=<надёжный_пароль>`
3. Назначьте домен **`https://catalog.medinamoda.kz`** сервису **`frontend`** (порт `80`).
4. Выполните деплой — контейнер `backend` автоматически применит миграции (`migrate`) и соберёт статику (`collectstatic`).
5. В терминале контейнера `backend` в Coolify выполните один раз:
   ```bash
   python manage.py seed_initial_data --with-complex-coffee
   ```
   *(Суперадмин создаётся автоматически при старте из переменных `DJANGO_SUPERUSER_*`; если их не задавали — выполните `python manage.py createsuperuser`.)*
6. Откройте `https://catalog.medinamoda.kz/admin/telegram`, укажите токен бота, `https://catalog.medinamoda.kz`, выберите режим **Webhook** и нажмите **«Сохранить и подключить бота»**.

---

## 5. Локальная разработка и тестирование (без Docker)

### Backend (Python 3.12+)
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_initial_data --with-samples
python manage.py test
python manage.py runserver
```

Для запуска polling-бота локально в отдельном терминале:
```bash
python manage.py run_telegram_bot
```

### Frontend (Node 20+)
```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (прокси /api и /media -> http://localhost:8000)
npm run build    # продакшен-сборка
```

---

## 6. Windows-агент печати накладных (`print_agent/`)

Портативное Windows-приложение **`MmodaPrintAgent.exe`** (C# / .NET 8 WinForms) для автоматической печати накладных при поступлении новых заказов.

### Основные возможности
- **Сворачивание в системный трей**: нажатие `✕` сворачивает приложение в трей (оно продолжает работать в фоне); полное завершение с переводом в статус `Оффлайн` — через пункт `Выход` в меню трея.
- **Прямое подключение к PostgreSQL 16**: ввод `Host`, `Port`, `Database`, `User`, `Password`, `SSL Mode` и имени агента прямо в окне программы (пароль шифруется локально средствами Windows DPAPI).
- **Мониторинг Онлайн / Оффлайн в бэкенде**: агент отправляет heartbeat каждые 15 секунд в таблицу `print_agents`. Статус виден в **Django Admin** (`/administrator/orders/printagent/`) и на странице **`/admin/telegram`**.
- **Два режима печати**:
  - **Чековый принтер** *(по умолчанию)* — термолента 58/80 мм, ширина 32/42/48 символов, опции QR-кода и автоотрезки (`GS V 0`).
  - **Принтер этикеток** — пресеты (`58×40`, `58×60`, `75×120`, `100×150 мм`) или произвольный размер `Ширина × Высота (мм)`, отступ, зазор GAP, альбомная/книжная ориентация, графический QR-код и авторазбивка длинных заказов на несколько этикеток.
- **Поддержка USB / Windows-принтеров и сетевых принтеров (`IP:9100`)**.
- **Повторная печать**: в Django Admin у любого заказа можно выбрать действие *«Отправить на повторную печать накладной»* — агент автоматически перепечатает заказ без изменения его бизнес-статуса.

### Сборка портативного `.exe` на Windows
1. Установите [.NET 8 SDK](https://dotnet.microsoft.com/en-us/download/dotnet/8.0).
2. Перейдите в папку `print_agent` и запустите `build_portable.bat` (или выполните вручную):
   ```bat
   cd print_agent
   build_portable.bat
   ```
3. Готовый автономный файл появится в `print_agent\dist\MmodaPrintAgent.exe` (его можно копировать на любой ПК с Windows 10/11 без установки .NET).
4. Также настроен GitHub Actions workflow `.github/workflows/build-print-agent.yml` для автоматической сборки `MmodaPrintAgent.exe` в артефактах репозитория.
