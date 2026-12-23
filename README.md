# Eatery

Eatery is a single-vendor food ordering platform. The project is organized as a
Quasar/Vue frontend and a Django REST backend.

## Phase 1: Project setup

### Frontend

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

### Backend

Create and activate a virtual environment, then install the backend packages:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item ..\.env.example ..\.env
py manage.py migrate
py manage.py check
py manage.py runserver
```

Configure the MySQL connection in the root `.env` file before running database
migrations. The Django settings read database credentials and other local
configuration from environment variables.

Run the backend tests with the SQLite-only test settings:

```powershell
py manage.py test accounts menu --settings=config.test_settings
```

## Phase 2: Phone and OTP authentication

Only accounts created beforehand in Django admin can sign in. Add a phone
account to each user and select the buyer or vendor role. The OTP request and
verification endpoints are under `/api/auth/otp/`; access and refresh JWTs are
returned after a successful verification. OTP login and order updates use the
same SMS backend and standard message path. With `DJANGO_DEBUG=true`, the OTP
is also printed in the backend terminal; the terminal fallback is disabled
when `DJANGO_DEBUG=false`. In production, a provider failure is returned
instead of exposing OTPs in logs. Configure the SMS provider credentials and,
for MNotify, its approved `MNOTIFY_SENDER_ID` in the root `.env` or
`backend/.env`; keep credentials on the backend. Automated tests use a console
backend override so they never send live messages. Order confirmation and
status texts are sent only to buyers who explicitly enable order SMS updates
from their dashboard. Set `ORDER_SMS_BACKEND` to select the shared provider.
See the [MNotify API documentation](https://developer.bms.africa/).

## Phase 3: Buyer and vendor dashboards

Sign in with an existing buyer or vendor account to open its role-specific
dashboard. Dashboard account details come from the authenticated `/api/auth/me/`
endpoint. Orders, messages, and sales sections are marked with their
planned phase until those features are connected.

## Phase 4: Categories and food management

Vendors can manage categories and food items from **Manage Menu**, including
images (up to 5 MB), prices, descriptions, and availability. Menu API writes
require a vendor JWT; public menu reads include available items only. Newly
available items appear in the buyer dashboard preview. Media files are served
locally in development; configure production media storage before deployment.

## Phase 5: Buyer menu browsing

Buyers can browse available food, search names/descriptions/categories, and
filter by category. Items marked unavailable are excluded by the menu API.

## Phase 6: Cart and checkout

Buyers can add available meals to a persistent cart, change quantities, remove
items, and place pickup orders. Checkout rechecks current availability and
prices, snapshots the order, and submits it as pending vendor acceptance.
Online payment is not included; vendor order management begins in Phase 7.

## Phase 7: Order management

Buyers can view order history and track statuses from pending through
completed, and cancel pending orders. Vendors can filter and manage customer
orders, accept or reject new orders, advance accepted/preparing/ready orders,
mark collected orders completed, and see completed-sales totals.

## Phase 8: Buyer-vendor messaging

Buyers are connected to the single vendor conversation automatically. Vendors
can open conversations with buyers, view unread counts, mark conversations
read, send text messages, and receive live WebSocket updates. Messages use JWT
authentication and are accessible only to participants in their conversation.

## Phase 9: Notifications

The app stores in-app notifications for new orders, order confirmations, order
status changes, order cancellations, and new messages. Buyers who opt in also
receive SMS confirmations and order-status updates, including collection
readiness and completion. Users can view unread counts, open updates, mark
individual notifications read, or mark all as read. The backend also attempts
email delivery when an account has an email address. Development uses Django's
console email backend; production should configure SMTP or a transactional
email provider through `DJANGO_EMAIL_BACKEND`. Automated service-announcement
SMS is not included.

## Phase 10: Testing and deployment preparation

Backend verification:

```powershell
cd backend
python manage.py test accounts menu orders messaging notifications --settings=config.test_settings
python manage.py check --settings=config.test_settings
python manage.py makemigrations --check --dry-run --settings=config.test_settings
python manage.py collectstatic --noinput --settings=config.settings
```

Production checklist:

- Set `DJANGO_DEBUG=false` (the default), a unique `DJANGO_SECRET_KEY`, and exact
  `DJANGO_ALLOWED_HOSTS`. On Render, the service's
  `RENDER_EXTERNAL_HOSTNAME` is also added automatically.
- The backend root (`/`) returns a small JSON health response and can be used
  as the Render health check path.
- Configure `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` for the deployed
  frontend and backend origins.
- Configure a production SMS backend and a real email backend.
- Use MySQL credentials with the minimum required database privileges.
- Use HTTPS at the reverse proxy and set `DJANGO_SECURE_SSL_REDIRECT=true`.
- Serve Django static and media files through durable storage/CDN/object
  storage; the local `MEDIA_ROOT` is for development only.
- Run Django behind Daphne/Uvicorn or an ASGI server for Channels. Set
  `CHANNEL_LAYERS_BACKEND=channels_redis.core.RedisChannelLayer` and
  `REDIS_URL` for multiple application processes.
- Run database migrations and create the administrator/vendor account before
  opening login to buyers.
