# Trekking Management Application — "Ridgeline"

A web-based trekking management system built with Flask for managing trek organizers, staff, and participants. Branded **Ridgeline** in the UI.

## Tech Stack
- Backend: Flask (Python)
- Frontend: Jinja2 + HTML + CSS + Bootstrap 5 (custom "Ridgeline" design system on top)
- Database: SQLite (programmatically created via SQLAlchemy — no manual DB tools)
- Charts: ApexCharts (CDN) · Animations: Animate.css (CDN)

## Roles
- **Admin** — pre-seeded, manages all treks, staff, and users
- **Trek Staff** — registers and manages assigned treks after admin approval
- **User (Trekker)** — registers and books treks

## Setup
```bash
pip install -r requirements.txt
python seed.py         # creates DB tables + seeds the admin user
python app.py          # runs on http://127.0.0.1:5001 (PORT env var to override)
```

Optional — populate realistic demo data (staff, trekkers, treks, bookings):
```bash
python seed_demo.py            # only fills an empty DB
python seed_demo.py --reset    # wipe and rebuild demo data
```

## Default Admin Credentials
- Email: `admin@trek.com`
- Password: `admin123`

## Docs
- `DEV_NOTES.md` — architecture, DB schema, business logic, API reference
- `LIBRARY_METHODS.md` — every library method used (viva prep)
- `DEMO_SCRIPT.md` — demo narration with backend explanations
