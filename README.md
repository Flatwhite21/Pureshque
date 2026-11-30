# Pureshque — Веб-платформа для расчёта КБЖУ, ведения дневника питания и анализа рациона

> **Учебный проект**

Веб-сервис для расчёта КБЖУ блюд, ведения дневника питания, отслеживания веса и анализа рациона.

---

## 1. Назначение и возможности

**Pureshque** помогает людям контролировать питание, массу тела и качество рациона.

* **Каталог продуктов:** пополняемая база с КБЖУ на 100 г, категориями, поиском, фильтрами и поиском во внешней базе (Open Food Facts).
* **Конструктор рецептов:** вес блюда, суммарное КБЖУ, КБЖУ на 100 г и на порцию, создание, редактирование, удаление, фото.
* **Дневник питания:** завтрак, обед, ужин, перекусы по датам, итоги дня, история за неделю / месяц / всё время.
* **Персональная норма:** суточная потребность по формуле **Миффлина-Сан Жеора**, прогресс за день, рекомендации.
* **Аналитика:** калории по дням, БЖУ, круговая диаграмма, динамика веса, средние / минимум / максимум, сравнение с нормой.
* **Экспорт:** дневник за период в PDF (с полем для подписи диетолога), рецепты в XLSX, аналитический отчёт в PDF.
* **Администрирование:** пользователи, модерация продуктов и рецептов, резервные копии БД с загрузкой на Яндекс.Диск.
* **Интеграции:** email (подтверждение регистрации, сброс пароля), вход через Яндекс и ВК.

---

## 2. Демо-аккаунты

Создаются командой `seed` (см. ниже).

| Роль | Email | Пароль |
|---|---|---|
| Пользователь | alexandra@pureshque.ru | demo12345 |
| Администратор | admin@pureshque.ru | admin12345 |

---

## 3. Запуск

Адреса после запуска:

* Сайт: http://localhost:3000
* API: http://localhost:8000/api/
* Админка Django: http://localhost:8000/admin/

### Вариант 1. Docker

Нужен запущенный Docker Desktop.

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

Backend сам создаст миграции, таблицы и демо-данные. Суперпользователь для админки Django:

```bash
docker compose exec backend python manage.py createsuperuser
```

Остановить: `Ctrl+C`, затем `docker compose down`.

### Вариант 2. Без Docker

Нужны Python 3.12 или 3.13 и Node.js 20+. База данных не нужна: используется SQLite.

> Python 3.14 официально не поддерживается Django 5.1. Если возникают странные ошибки, используйте Python 3.12 или 3.13.

#### Окно терминала 1 — backend

**macOS / Linux:**

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations users products recipes diary exports
python manage.py migrate
python manage.py seed
python manage.py runserver 8000
```

**Windows (PowerShell):**

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations users products recipes diary exports
python manage.py migrate
python manage.py seed
python manage.py runserver 8000
```

Если PowerShell блокирует активацию окружения:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

После активации окружения в начале строки терминала появится `(venv)`.

#### Окно терминала 2 — frontend (из корня проекта)

```bash
npm install --legacy-peer-deps
npm run dev
```

Откройте адрес, который напечатает Vite (обычно http://localhost:3000; если порт занят, Vite возьмёт следующий, например 3001). Запросы `/api` и `/media` проксируются на backend (см. `vite.config.ts`), поэтому backend должен быть запущен.

#### Повторный запуск

Миграции и `seed` повторять не нужно:

```bash
cd backend && source venv/bin/activate && python manage.py runserver 8000   # окно 1
npm run dev                                                                 # окно 2
```

---

## 4. Свежий запуск с нуля

### Освободить занятые порты

**macOS / Linux:**

```bash
lsof -ti tcp:3000-3010,8000 | xargs kill -9 2>/dev/null; echo "порты свободны"
```

Проверка (пустой вывод = порты свободны):

```bash
lsof -i tcp:3000-3010,8000
```

**Windows (PowerShell):**

```powershell
foreach ($p in 3000..3010 + 8000) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force } }
```

### Сбросить данные

Из корня проекта (macOS / Linux). Папки `venv` и `node_modules` не затрагиваются:

```bash
rm -f backend/db.sqlite3
rm -rf backend/media backend/backups
find backend -type d -name migrations -path "*apps/*" -exec rm -rf {} + 2>/dev/null
find backend -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null
```

Затем повторите шаги backend из раздела 3 (`makemigrations`, `migrate`, `seed`, `runserver`).

Для Docker: `docker compose down -v` и снова `docker compose up --build` (`-v` удаляет и базу в томе).

После сброса базы выйдите из аккаунта в браузере или откройте окно инкогнито: старый токен входа больше не подойдёт.

---

## 5. Тесты

```bash
cd backend
python -m pytest tests/
```

---

## 6. Настройка интеграций (`.env`)

Без этих настроек основное приложение работает полностью.

| Что | Как настроить |
|---|---|
| Email | По умолчанию письма (подтверждение, сброс пароля) **печатаются в консоль backend**. Для реальной отправки: `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` и `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` |
| Вход через Яндекс / ВК | Зарегистрируйте приложение, впишите `*_CLIENT_ID`, `*_CLIENT_SECRET`, `*_REDIRECT_URI`. Без этого кнопки сообщают, что вход не настроен |
| Яндекс.Диск | `YANDEX_DISK_OAUTH_TOKEN`. Без токена копии остаются в `backend/backups/` |
| Open Food Facts | Ключ не нужен, требуется интернет |

