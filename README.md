# SplitX

Split group expenses, scan receipts and settle up.

- **Backend**: Django + Django REST Framework, PostgreSQL, JWT auth (`Backend/`)
- **Frontend**: Next.js 15 (App Router) + Tailwind (`frontend/`)

## How the frontend talks to the backend

The browser only ever calls its own origin (`/api/...`). A route handler in
`frontend/src/app/api/[...path]/route.ts` forwards those requests to the Django server
named by `BACKEND_ORIGIN`. This keeps the refresh-token cookie first-party (Safari and
Chrome block cross-site cookies) and means no CORS configuration is needed.

Sessions: login returns a 15-minute access token (kept in `localStorage`) and sets an
HttpOnly refresh cookie. When the access token expires the frontend silently refreshes it,
and on page load it restores the session from the refresh cookie.

## Run locally

**Backend**

```bash
cd Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set DATABASE_URL and DJANGO_SECRET_KEY
python manage.py migrate
python manage.py runserver     # http://localhost:8000
```

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env.local     # defaults work for local development
npm run dev                    # http://localhost:3000
```

Receipt scanning needs the Tesseract OCR binary on the backend machine
(`apt install tesseract-ocr`, or set `TESSERACT_CMD`). Without it, scanning still works but
the person is asked to type the merchant, date and total themselves.

## Deploy (Render + Vercel)

**Render (Django)**: set `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_DEBUG=False`,
`DJANGO_ALLOWED_HOSTS`, `DJANGO_TRUST_X_FORWARDED_PROTO=True`, and
`FRONTEND_BASE_URL=https://<your-vercel-app>.vercel.app` (used for invitation links and QR codes).

**Vercel (Next.js)**: set

| Variable | Value |
| --- | --- |
| `BACKEND_ORIGIN` | `https://<your-render-service>.onrender.com` (no `/api`) |
| `NEXT_PUBLIC_API_BASE_URL` | `/api` |

Uploaded files (avatars, group images, receipts) are stored on the Django server's disk. On a
host with an ephemeral disk they disappear on redeploy, so use object storage for anything permanent.

## Tests

```bash
cd Backend
DATABASE_URL=postgresql://... python manage.py test     # 406 tests; use PostgreSQL, SQLite hides locking bugs
cd ../frontend && npx tsc --noEmit && npm run build
```
