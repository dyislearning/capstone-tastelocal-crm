# TasteLocal

**Jiak Ba Buay?** — *Find. Book. Jiak.*

A mobile-first web platform connecting travellers with authentic local food experiences in **East Singapore**, while giving small vendors a simple way to manage bookings and communicate across languages.

> **Beta MVP** — scoped to East Singapore only.

---

## Project Overview

TasteLocal helps tourists discover hawkers, cafés, and local eateries in East Singapore, plan food itineraries, book tables in seconds (no account required), and exchange messages with vendors through AI-assisted translation. Vendors use a dedicated portal to accept or decline bookings, reply in their preferred language, and manage their stall profile.

### In Scope (MVP)

| Area | Description |
|------|-------------|
| **User Interface** | Mobile-first, Tailwind CSS, vibrant editorial design |
| **Search & Discovery** | Map-based vendor browse, filters (cuisine, price, dietary), location sorting |
| **Itinerary Planner** | Quick Start presets and AI-assisted multi-day meal planning |
| **Booking Management** | Guest booking, confirmation, status tracking, cancellation |
| **Review Management** | Post-visit reviews linked from accepted bookings |
| **Vendor Dashboard** | Booking responses, profile editing, review visibility |
| **AI Translation** | Groq-powered guest ↔ vendor message translation |
| **Guest Records** | Auto-created from booking and itinerary forms |
| **Admin Dashboard** | Django admin for full platform data management |

### Out of Scope

- Other Singapore regions beyond East
- Wayfinding / turn-by-turn navigation
- Native iOS/Android apps
- Online payments
- Real-time availability calendars
- Self-service vendor onboarding
- Full multi-language UI
- Advanced analytics, production hardening, or load testing

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Django 5+ |
| Database | MySQL (`tastelocaldb`) — SQLite fallback available |
| Frontend | HTML, Tailwind CSS (CDN), JavaScript |
| AI Translation | Groq API (`llama-3.1-8b-instant`) |
| Image handling | Pillow |

---

## Setup and Installation

### Prerequisites

- Python 3.11+
- MySQL 8+ (local instance with schema `tastelocaldb`)
- Groq API key (optional but required for live translations)

### 1. Clone and enter the project

```bash
cd Projects/tastelocal
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

Copy the example env file and edit values:

```bash
copy .env.example .env       # Windows
# cp .env.example .env       # macOS/Linux
```

Key variables in `.env`:

```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=true

MYSQL_DATABASE=tastelocaldb
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.1-8b-instant
```

Set `USE_SQLITE=1` in `.env` if you want a quick SQLite fallback instead of MySQL.

### 5. Prepare the database

Create the MySQL schema (if not already done), then run migrations:

```bash
python manage.py migrate
```

### 6. Seed sample data

```bash
python manage.py seed_data
```

This loads East Singapore vendors, guest records, sample bookings/reviews, and vendor portal accounts.

### 7. Create the admin superuser

```bash
python manage.py ensure_admin
```

Default credentials:

| Field | Value |
|-------|-------|
| Username | `admin` |
| Password | (enter password) |

### 8. Run the development server

```bash
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in your browser.

---

## Dependencies and Workflow

### Python packages (`requirements.txt`)

- `Django` — web framework
- `PyMySQL` — MySQL driver
- `Pillow` — vendor image uploads
- `python-dotenv` — environment configuration

### Typical development workflow

```
.env config → migrate → seed_data → ensure_admin → runserver
```

| Command | Purpose |
|---------|---------|
| `python manage.py migrate` | Apply database schema changes |
| `python manage.py seed_data` | Load vendors, guests, bookings, reviews |
| `python manage.py seed_data --reset-test-data` | Clear and re-seed test guest/booking data |
| `python manage.py ensure_admin` | Create/update superuser for `/admin/` |
| `python manage.py runserver` | Start local dev server |
| `python manage.py test core.tests.test_features` | Run automated feature smoke tests |

### Key URLs

| URL | Purpose |
|-----|---------|
| `/` | Homepage |
| `/discover/` | Search & map discovery |
| `/itinerary/` | Itinerary planner |
| `/vendor/<slug>/` | Vendor detail page |
| `/vendor/<slug>/book/` | Booking form |
| `/vendor-portal/login/` | Vendor login |
| `/vendor-portal/dashboard/` | Vendor dashboard |
| `/admin/` | **Admin dashboard** (superuser) |

### Test accounts

**Admin (Django admin dashboard)**

- Username: `admin`
- Password: `passywordy`
- URL: http://127.0.0.1:8000/admin/

**Vendor portal** (after `seed_data`)

- Username: `<vendor-slug>` (e.g. `awfully-chocolate`, `janggut-laksa`)
- Password: `vendor123`

---

## Main Features

### For Travellers

- Browse and filter vendors on an interactive map (East Singapore)
- Plan trips via **Quick Start** (Hidden Gems, Favourites, Surprise) or **Plan with AI**
- Book without creating an account — name, email, and preferences only
- Write special requests in any language; vendors see an AI translation
- Track booking status, cancel via secure link, leave reviews after accepted visits
- Read vendor replies translated into the traveller's chosen language

### For Vendors

- Log in to the vendor portal with a slug-based account
- View pending bookings with translated guest requests
- Accept or decline bookings with optional replies in the vendor's preferred language
- Edit stall profile (name, description, hours, dietary tags, photo, preferred language)
- View recent reviews (including guest email for follow-up)

### For Administrators (`/admin/`)

Full CRUD via Django's built-in admin:

- **Vendors** — add, edit, delete stalls; manage location, cuisine, images, discovery flags, dietary tags, linked portal user, and preferred language
- **Bookings** — manage status, requests, translations, and vendor notes
- **Guests** — view and edit traveller records
- **Reviews** — moderate submitted reviews
- **Itineraries** — inspect saved plans
- **Dietary tags** — maintain tag vocabulary
- **Users** — manage Django auth accounts (vendor portal links)

Bulk admin actions include activate/deactivate vendors and batch-update booking status.

### AI Translation

Powered by Groq (`llama-3.1-8b-instant`):

- **Traveller → Vendor:** special request translated into the vendor's preferred language
- **Vendor → Traveller:** vendor reply translated into the guest's language

API keys are read from `.env` on each request — no server restart needed after key changes.

---

## Guidelines

### For developers

- Keep changes scoped to **East Singapore** vendors and data
- Store secrets in `.env` — never commit real API keys or passwords
- Run `python manage.py test core.tests.test_features` before submitting changes
- Use `seed_data --skip-translations` during automated tests to avoid Groq rate limits
- Vendor slugs must remain URL-safe and unique; admin auto-generates slugs from names

### For administrators

- Use `/admin/` to onboard new vendors: create the vendor record, then link or create a `vendor_user` account
- Deactivate vendors with `is_active=False` rather than deleting records with booking history
- Ratings (`rating`, `review_count`) are auto-calculated — edit reviews instead of overriding scores manually
- After changing a vendor's preferred language in admin, existing booking translations refresh on next dashboard load

### For vendors (portal)

- Reply in your **preferred language** — travellers see a translation automatically
- Accept bookings to generate a review link for the guest
- Update dietary tags and opening hours in the Profile tab so discovery filters stay accurate

### For travellers

- Select **Your language** on the booking form so vendor replies are translated correctly
- Special requests can be written in any language
- Use the booking status link to check acceptance and read vendor messages

---

## Project Structure

```
tastelocal/
├── config/           # Django settings and URL routing
├── core/             # Models, views, forms, admin, utilities
├── templates/        # HTML templates
├── static/           # CSS, JS, images
├── media/            # Uploaded vendor images
├── db/               # SQL schema reference
├── docs/             # IA and UML diagrams
├── Wireframes/       # UI wireframe references
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## License

Academic / module prototype — not licensed for commercial production use without further hardening.
