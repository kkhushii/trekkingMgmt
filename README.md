# Trekking Management Application

A web-based trekking management system built with Flask for managing trek organizers, staff, and participants.

## Tech Stack
- Backend: Flask (Python)
- Frontend: Jinja2 + HTML + CSS + Bootstrap
- Database: SQLite (programmatically created)

## Roles
- **Admin** — pre-seeded, manages all treks, staff, and users
- **Trek Staff** — registers and manages assigned treks after admin approval
- **User (Trekker)** — registers and books treks

## Setup
```bash
pip install -r requirements.txt
python seed.py       # creates DB and seeds admin
python app.py        # runs on http://127.0.0.1:5000
```

## Default Admin Credentials
- Email: `admin@trek.com`
- Password: `admin123`
