# Transport Platform

A greenfield transportation booking platform with a reliable three-phase payment pipeline:

1. **Seat Locking** — Redis TTL lock (10 min) + PostgreSQL `SELECT FOR UPDATE` decrement
2. **Payment Processing** — Stripe Checkout (signed webhooks, Stripe Connect for operator payouts)
3. **Confirmation** — Transactional outbox (email via AWS SES, SMS via Twilio, push via FCM)

---

## Project Structure

```
transport-platform/
├── backend/          # FastAPI + SQLAlchemy + Celery
├── frontend/         # React + TypeScript + MUI
└── infrastructure/   # docker-compose.yml
```

---

## Quick Start (Local)

### 1. Start infrastructure

```bash
cd infrastructure
docker-compose up -d db redis
```

### 2. Backend

```bash
cd backend
cp .env.example .env
# Edit .env with your Stripe/AWS/Twilio keys

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### 3. Celery workers

```bash
# Worker (processes notifications + payouts)
celery -A app.tasks.celery_app worker --loglevel=info

# Beat scheduler (runs every 30s / 5min tasks)
celery -A app.tasks.celery_app beat --loglevel=info
```

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

---

## Payment Flow

```
Passenger selects trip
      ↓
POST /bookings/              → Creates DRAFT booking
      ↓
POST /bookings/{id}/lock     → Redis NX lock + DB decrement → SEAT_LOCKED
      ↓
POST /bookings/{id}/payment-session  → Stripe Checkout URL → PAYMENT_PENDING
      ↓
[Passenger pays on Stripe hosted page]
      ↓
POST /payments/webhook/stripe  → Verified Stripe webhook
      ↓
  Success → CONFIRMED + email/SMS/push queued + payout scheduled
  Failure → PAYMENT_FAILED + seat released
```

## Cancellation Policy

| Time before departure | Refund |
|---|---|
| > 24 hours | 100% |
| 2 – 24 hours | 50% |
| < 2 hours | None |

---

## Environment Variables

See `backend/.env.example` for all required variables.

Key ones:
- `STRIPE_SECRET_KEY` — from [Stripe Dashboard](https://dashboard.stripe.com/apikeys)
- `STRIPE_WEBHOOK_SECRET` — from [Stripe Webhooks](https://dashboard.stripe.com/webhooks)
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` — IAM user with `ses:SendEmail`
- `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` — from [Twilio Console](https://console.twilio.com)

## Stripe Webhook Setup

Register this endpoint in your Stripe Dashboard:
```
https://yourdomain.com/payments/webhook/stripe
```

Events to enable:
- `checkout.session.completed`
- `checkout.session.expired`
- `payment_intent.payment_failed`
