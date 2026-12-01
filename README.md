# Pureshque — Веб-платформа для расчёта КБЖУ, ведения дневника питания и анализа рациона

> **Учебный проект**

Веб-сервис для расчёта КБЖУ блюд, ведения дневника питания, отслеживания веса и анализа рациона.

---

## 1. Назначение и возможности

**Pureshque** помогает людям контролировать питание, массу тела и качество рациона.

* **Каталог продуктов:** около 190 продуктов с КБЖУ на 100 г, категориями, поиском, фильтрами, фото и поиском во внешней базе (Open Food Facts).
* **Конструктор рецептов:** вес блюда, суммарное КБЖУ, КБЖУ на 100 г и на порцию, способ приготовления, создание, редактирование, удаление, фото. В базе 30+ готовых блюд.
* **Дневник питания:** завтрак, обед, ужин, перекусы по датам, итоги дня, история за неделю / месяц / всё время.
* **Персональная норма:** суточная потребность по формуле **Миффлина-Сан Жеора**, прогресс за день, рекомендации.
* **Аналитика:** калории по дням, БЖУ, круговая диаграмма, динамика веса, средние / минимум / максимум, сравнение с нормой.
* **Экспорт:** дневник за период в PDF (с полем для подписи диетолога), рецепты в XLSX, аналитический отчёт в PDF.
* **Администрирование:** пользователи, модерация продуктов и рецептов, резервные копии БД с загрузкой на Яндекс.Диск.
* **Аккаунт:** вход по email или телефону и паролю, вход по коду из SMS, вход через VK ID и Яндекс ID, подтверждение пароля при регистрации, подтверждение email и телефона, восстановление пароля, редактирование имени, email, телефона, пароля и фото профиля.

---

## 2. Тестовые аккаунты

Создаются командой `seed`.

* Пользователь: `user@pureshque.ru` или `+7 999 000-00-01`, пароль `user`
* Администратор: `admin@pureshque.ru` или `+7 999 000-00-02`, пароль `admin`

Короткие логины `user` и `admin` тоже работают.

---

## 3. Запуск

Адреса после запуска:

* Сайт: http://localhost:3000
* API: http://localhost:8000/api/
* Админка Django: http://localhost:8000/admin/

### Вариант 1. Docker

Нужен запущенный Docker Desktop.

```bash
cp .env.example .env        # если файла .env ещё нет; Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

Backend сам применит миграции и заполнит базу тестовыми данными. Суперпользователь для админки Django:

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
python3 manage.py migrate
python3 manage.py seed
python3 manage.py runserver 8000
```

**Windows (PowerShell):**

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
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
find backend -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null
```

Затем повторите шаги backend из раздела 3 (`migrate`, `seed`, `runserver`).

Для Docker: `docker compose down -v` и снова `docker compose up --build` (`-v` удаляет и базу в томе).

После сброса базы выйдите из аккаунта в браузере или откройте окно инкогнито: старый токен входа больше не подойдёт.

---

## 5. Обновление существующей базы

Если вы уже запускали проект раньше, обновите базу без потери данных:

```bash
cd backend && source venv/bin/activate
python manage.py migrate     # добавит поля телефона
python manage.py seed        # добавит новые продукты и блюда, пользователей не трогает
```

---

## 6. Тесты

```bash
cd backend
python -m pytest tests/
```

---

## 7. Настройка (`.env`)

Файл `.env` читает только Docker (шаблон — `.env.example`). Без Docker он не нужен. Всё, что ниже, необязательно: без настройки приложение полностью работает.

| Что | Как настроить |
|---|---|
| Email | По умолчанию письма (подтверждение, сброс пароля) **печатаются в консоль backend**. Для реальной отправки: `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` и `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` |
| SMS (вход по телефону, подтверждение номера) | Ключ `SMS_RU_API_ID` с sms.ru. Без ключа код печатается в консоль backend и показывается прямо в форме (режим разработки, `DEBUG=True`) |
| VK ID | Создайте приложение на https://id.vk.com/about/business/go, в Redirect URL укажите `http://localhost:3000/auth/vk/callback`, впишите `VK_CLIENT_ID` и `VK_CLIENT_SECRET` |
| Яндекс ID | Создайте приложение на https://oauth.yandex.ru/client/new, права `login:email` и `login:info`, Callback URI `http://localhost:3000/auth/yandex/callback`, впишите `YANDEX_CLIENT_ID` и `YANDEX_CLIENT_SECRET` |
| Яндекс.Диск | `YANDEX_DISK_OAUTH_TOKEN`. Без токена копии остаются в `backend/backups/` |
| Open Food Facts | Ключ не нужен, требуется интернет |

Если ключи VK или Яндекса не указаны, при нажатии на кнопку входа появится подсказка, что именно нужно настроить.

---|---|
| Email | По умолчанию письма (подтверждение, сброс пароля) **печатаются в консоль backend**. Для реальной отправки: `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` и `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` |
| Вход через Яндекс / ВК | Зарегистрируйте приложение, впишите `*_CLIENT_ID`, `*_CLIENT_SECRET`, `*_REDIRECT_URI` |
| Яндекс.Диск | `YANDEX_DISK_OAUTH_TOKEN`. Без токена копии остаются в `backend/backups/` |
| Open Food Facts | Ключ не нужен, требуется интернет |

---

## 8. Частые проблемы

| Симптом | Решение |
|---|---|
| «Ошибка сервера» / «Нет связи с сервером» | Backend не запущен, либо не выполнены `migrate` и `seed` |
| `no such table` | Удалите `backend/db.sqlite3` и повторите `migrate`, `seed` |
| Не входит под `user` / `admin` | Не выполнен `seed` (если в базе уже есть пользователи, он пропускается — сбросьте базу, раздел 4) |
| Порт занят | Освободите порты командой из раздела 4 |
| `npm install` ругается на peer dependencies | Используйте `npm install --legacy-peer-deps` |
| Не открывается окно PDF | Разрешите всплывающие окна для сайта |
| Ссылки подтверждения email / сброса пароля | Смотрите в окне backend: письма печатаются туда |
