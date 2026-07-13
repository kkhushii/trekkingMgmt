# 🎬 Demo Narration Script — Trekking Management Application ("Ridgeline")

> **Target: 6–8 minutes.** Read the *italic* parts aloud. **[ACTION]** = what to click/type.
> **[BACKEND]** lines explain what happens in the code behind that click — say these to show
> you understand the backend, not just the UI. The examiner is grading understanding.

## ✅ Flow checklist (tick these off during the demo)

1. Landing page at `/` — three role cards
2. Trekker: home (upcoming trek + countdown) → browse/filter → book (slots drop) → cancel (slots restore)
3. Guards: duplicate booking blocked · non-Open trek blocked · blacklisted login blocked
4. Staff approval: register staff → login blocked ("pending") → admin approves → login works
5. Staff: manage trek — slots, participant contact, Mark as Completed
6. Admin: dashboard → create trek + assign staff → Approve & Open → delete-with-bookings refused
7. API: open `/api/treks` in a tab

---

## PART 1 — Intro (0:00 – 0:30)

*"Hello, my name is [your name]. This is my Modern Application Development 1 project — a Trekking Management Application. It's a Flask web app that manages treks across three roles: an Admin who runs everything, Trek Staff who guide treks, and Users — the trekkers who book them. It's built with Flask, SQLite, Jinja2 templates, and Bootstrap."*

---

## PART 2 — Setup & Starting the App (0:30 – 1:45)

**[ACTION]** Show terminal in the project folder.

*"First I install the dependencies."*

**[ACTION]**
```bash
pip install -r requirements.txt
```

*"This installs Flask, Flask-Login for authentication, Flask-SQLAlchemy to talk to the database, and Werkzeug for password hashing."*

*"Next I create the database — and this is done programmatically, as required, not by hand."*

**[ACTION]**
```bash
python3 seed.py
python3 seed_demo.py   # optional: fills the DB with realistic demo data
```

**[BACKEND]** *"When this runs, it calls `db.create_all()`. That function reads my four model classes in models.py — User, Trek, Booking, and StaffProfile — and automatically generates the SQL CREATE TABLE statements. It then inserts the admin user, hashing the password with Werkzeug before storing it, so no password is ever saved in plain text. The result is a single SQLite file at instance/trekking.db."*

*"Now I start the server."*

**[ACTION]**
```bash
python3 app.py
```

**[BACKEND]** *"This runs `create_app()` in app.py, which builds the Flask app: it loads config, connects the database, sets up Flask-Login, and registers my route files as Blueprints — one each for auth, admin, staff, user, and the API. It runs on port 5001 because macOS reserves 5000 for AirPlay."*

---

## PART 3 — Architecture Overview (1:45 – 2:30)

**[ACTION]** Open `http://127.0.0.1:5001` — the Ridgeline landing page appears with three role cards (Trekker / Trek Staff / Admin). Click through to sign in.

*"Quickly, how it's structured. The app is split by role using Flask Blueprints — separate route files keep the code organized. The database has four linked tables."*

**[BACKEND]** *"The key link is the Booking table: it has two foreign keys — one to a User and one to a Trek. That's what connects everything. Every booked slot maps to a real user through that table, which is why the counts you'll see always tie back to actual bookings. Staff have a one-to-one StaffProfile table holding their approval status, and Treks have an assigned_staff_id foreign key pointing to the staff user."*

---

## PART 4 — Admin Role (2:30 – 4:15)

**[ACTION]** Log in: `admin@trek.com` / `admin123`

**[BACKEND]** *"When I submit this, the login route queries the user by email with `User.query.filter_by(email=...).first()`, then uses `check_password_hash` to verify the password against the stored hash. On success it calls `login_user()`, which sets a signed session cookie, and redirects me based on my role — admin goes to the admin dashboard."*

**[ACTION]** Point at dashboard stats + charts.

**[BACKEND]** *"These numbers are live counts — the route runs `Trek.query.count()`, `Booking.query.count()`, and so on, on each load, so they're never stale. The charts are rendered by ApexCharts, and I pass the data from Flask into the template as JSON using the tojson filter."*

**[ACTION]** Go to **Treks** tab.

*"Here the admin manages treks — create, edit, delete. Notice the 'Booked' column."*

**[BACKEND]** *"That count isn't stored — it's computed live per trek with `Booking.query.filter_by(trek_id=..., status='Booked').count()`. So it can never drift from reality."*

**[ACTION]** Click a "Booked" count → participant list.

*"...and it shows the exact users who booked. The numbers always trace back to real people."*

**[ACTION]** Go to **Staff** tab.

*"Staff register themselves but must be approved before they can log in."*

**[BACKEND]** *"When a staff registers, I create a StaffProfile with approval_status set to 'pending'. The login route checks this — if it's not 'approved', login is blocked. When I click Approve here, it flips that field to 'approved' and commits."*

**[ACTION]** Approve pending staff, then go to **Users** tab.

**[BACKEND]** *"Clicking a user name follows the relationship to load all their bookings. Blacklisting sets their status to 'blacklisted', and the login route refuses anyone with that status."*

---

## PART 5 — Trek Staff Role (4:15 – 5:15)

**[ACTION]** Log out, log in: `aarti@trek.com` / `staff123`

**[BACKEND]** *"The staff dashboard doesn't fetch all treks — it filters with `Trek.query.filter_by(assigned_staff_id=current_user.id)`, so a staff member only ever sees their own assigned treks."*

**[ACTION]** Click **Manage** on a trek.

**[BACKEND]** *"Before showing this page, the route checks that this trek's assigned_staff_id matches the logged-in staff. If someone tries to open a trek that isn't theirs, the server blocks it — that's enforced in the backend, not just hidden in the UI."*

*"Here staff update slots and status, and see the participant list."*

**[ACTION]** Change status to Completed (optional).

**[BACKEND]** *"When I mark a trek Completed, the route also runs a bulk update — `Booking.query.filter_by(status='Booked').update(...)` — flipping all its active bookings to Completed in one query, so the history stays consistent."*

---

## PART 6 — User / Trekker Role (5:15 – 6:30)

**[ACTION]** Log out, log in: `priya@example.com` / `trek123`

**[ACTION]** Go to **Browse Treks**, use filters.

**[BACKEND]** *"The filters build a query dynamically — it starts with only Open treks, then chains `.filter_by(difficulty=...)` or an `ilike` search on location depending on what's selected."*

**[ACTION]** Click **View Details** → **Book This Trek** → confirm.

**[BACKEND]** *"This is the core booking logic. Before creating the booking, the route runs three checks: is the trek status 'Open', are there slots left, and does a non-cancelled booking already exist for this user and trek — that's the duplicate check. Only if all pass does it create the Booking row, decrement available_slots by one, and commit. Because that check is server-side, overbooking is impossible even if someone manipulates the page."*

**[ACTION]** Go to **My Bookings**, cancel one.

**[BACKEND]** *"Cancelling sets the booking status to 'Cancelled' and adds the slot back — `available_slots += 1` — so it's freed for someone else."*

**[ACTION]** Show **History**.

*"History shows only her completed treks."*

---

## PART 7 — Extra Features / REST API (6:30 – 7:15)

*"Beyond the core requirements I added charts on all three dashboards, and a full REST API."*

**[ACTION]** (Optional) `curl http://127.0.0.1:5001/api/treks` in terminal.

**[BACKEND]** *"The API routes return JSON with jsonify instead of rendering HTML, so another program could use the same backend. It supports all four HTTP methods — GET, POST, PUT, DELETE — and uses a custom decorator that returns a 401 JSON error instead of redirecting, since a program can't read a login page."*

---

## PART 8 — Close (7:15 – 7:45)

*"To summarize: three roles with role-based access enforced in the backend, server-side prevention of overbooking and duplicate bookings, all tables linked through the Booking table so counts always reflect real data, and complete trek history. On top of the core requirements I added REST APIs, charts, and a trek detail page. Thank you for watching."*

---

## 📋 Quick reference (keep open while recording)

| Role | Login | Password |
|---|---|---|
| Admin | `admin@trek.com` | `admin123` |
| Staff | `aarti@trek.com` | `staff123` |
| Trekker | `priya@example.com` | `trek123` |

**URL:** `http://127.0.0.1:5001` · **Pending staff:** `ravi@trek.com` · **Non-bookable treks:** Chadar (Pending), Stok Kangri (Closed) · **Blacklisted:** `vikram@example.com`

## ⚠️ Before recording
1. **Internet ON** — Bootstrap, fonts, ApexCharts, Animate.css and trek cover images load from CDN; without it the page is unstyled and charts won't render.
2. Optionally run `python3 seed_demo.py --reset` for a clean, fully-populated demo dataset.
3. On the trekker home, the hero card shows Priya's next upcoming trek with a live countdown — open with that.
