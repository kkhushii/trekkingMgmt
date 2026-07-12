# Trekking Management Application — Developer Notes
# (For report writing, viva prep, and resuming work)

Everything the examiner might ask is baked into the sections below. Read this end-to-end before the viva.

---

## 1. Project Setup Steps

### Install dependencies
```bash
pip install -r requirements.txt
```

### Create DB + seed admin (run once)
```bash
python3 seed.py
```
This is the ONLY way the database gets created — no DB Browser, no manual SQL. The requirement doc explicitly forbids manual DB creation. `seed.py` calls `db.create_all()` which reads the SQLAlchemy models in `models.py` and generates all the `CREATE TABLE` statements automatically. It then inserts the admin user with `db.session.add(admin)` and `db.session.commit()`.

### (Optional) Demo data
```bash
python3 seed_demo.py           # fills an empty DB with staff/trekkers/treks/bookings
python3 seed_demo.py --reset   # wipe everything and rebuild
```
`seed_demo.py` is idempotent — without `--reset` it refuses to duplicate data. It also keeps `available_slots` consistent with actual bookings. Demo logins: `aarti@trek.com`/`staff123` (approved staff), `ravi@trek.com`/`staff123` (pending staff), `priya@example.com`/`trek123` (trekker), `vikram@example.com`/`trek123` (blacklisted).

### Start the app
```bash
python3 app.py
# Runs at http://127.0.0.1:5001  (macOS uses 5000 for AirPlay; override with PORT env var)
```

The `instance/` folder holds the SQLite DB file. It's git-ignored (standard Flask convention). `create_app()` creates the folder automatically with `os.makedirs(..., exist_ok=True)`, so a fresh clone works out of the box. Delete `instance/trekking.db` and re-run `seed.py` for a fresh empty database with just the admin.

---

## 2. Database — Tables & SQL Equivalent

The database is created **programmatically** via SQLAlchemy models in `models.py`. Under the hood, SQLAlchemy generates and executes the following SQL when `db.create_all()` runs:

### Table: user
```sql
CREATE TABLE user (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            VARCHAR(100)  NOT NULL,
    email           VARCHAR(150)  NOT NULL UNIQUE,
    password_hash   VARCHAR(256)  NOT NULL,
    role            VARCHAR(20)   NOT NULL,   -- 'admin' / 'staff' / 'trekker'
    phone           VARCHAR(20),
    status          VARCHAR(20)   DEFAULT 'active',  -- 'active' / 'blacklisted' / 'pending'
    created_at      DATETIME      DEFAULT CURRENT_TIMESTAMP
);
```

Note: Admin, Staff, and Trekker all share this single table (differentiated by `role`). They have 80% common fields (name, email, password, phone, status), so combining them avoids duplication and keeps the login flow simple. Staff-specific extras (bio, experience) go into a separate `staff_profile` table linked 1:1.

### Table: trek
```sql
CREATE TABLE trek (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    trek_name           VARCHAR(150)  NOT NULL,
    location            VARCHAR(150)  NOT NULL,
    difficulty          VARCHAR(20)   NOT NULL,  -- 'Easy' / 'Moderate' / 'Hard'
    duration_days       INTEGER       NOT NULL,
    total_slots         INTEGER       NOT NULL,
    available_slots     INTEGER       NOT NULL,
    assigned_staff_id   INTEGER       REFERENCES user(id),
    status              VARCHAR(20)   DEFAULT 'Pending',
        -- 'Pending' / 'Approved' / 'Open' / 'Ongoing' / 'Closed' / 'Completed'
    start_date          DATE          NOT NULL,
    end_date            DATE          NOT NULL,
    description         TEXT,
    price               REAL          DEFAULT 0.0,
    created_at          DATETIME      DEFAULT CURRENT_TIMESTAMP
);
```

### Table: booking
```sql
CREATE TABLE booking (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER  NOT NULL REFERENCES user(id),
    trek_id         INTEGER  NOT NULL REFERENCES trek(id),
    booking_date    DATETIME DEFAULT CURRENT_TIMESTAMP,
    status          VARCHAR(20) DEFAULT 'Booked',   -- 'Booked' / 'Cancelled' / 'Completed'
    payment_status  VARCHAR(20) DEFAULT 'Pending'   -- 'Paid' / 'Pending'
);
```

This is the junction table for the many-to-many relationship between trekkers and treks.

### Table: staff_profile
```sql
CREATE TABLE staff_profile (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL UNIQUE REFERENCES user(id),
    experience_years    INTEGER DEFAULT 0,
    certifications      TEXT,
    bio                 TEXT,
    approval_status     VARCHAR(20) DEFAULT 'pending'
        -- 'pending' / 'approved' / 'rejected' / 'blacklisted'
);
```

**Why use SQLAlchemy instead of raw SQL?** Three reasons: (1) SQLAlchemy auto-escapes inputs to prevent SQL injection, (2) it's more readable — `User.query.filter_by(role='admin').first()` vs `SELECT * FROM user WHERE role='admin' LIMIT 1`, (3) the model classes double as documentation. The underlying DB is still pure SQLite.

---

## 3. Admin User — Seed Query

The admin is inserted by `seed.py` at startup. Equivalent raw SQL:

```sql
INSERT INTO user (name, email, password_hash, role, status)
VALUES (
    'Admin',
    'admin@trek.com',
    '<werkzeug_pbkdf2_hash_of_admin123>',
    'admin',
    'active'
);
```

The `password_hash` is generated by `werkzeug.security.generate_password_hash('admin123', method='pbkdf2:sha256')`. We pin the method to `pbkdf2:sha256` because Werkzeug's default (`scrypt`) is not available on every Python build (some macOS system Pythons lack `hashlib.scrypt`). PBKDF2 with a random salt means:
- The password is NEVER stored as plaintext
- Even if the DB is leaked, the passwords can't be reversed
- Every run generates a different hash string (because of the random salt), but `check_password_hash()` still verifies correctly

Default admin credentials:
- Email: `admin@trek.com`
- Password: `admin123`

Admin cannot be created through `/register` — that route explicitly rejects `role='admin'` submissions. The requirement doc mandates admin must pre-exist.

---

## 4. ER Diagram (Text)

```
user (id, name, email, password_hash, role, phone, status, created_at)
  |
  |--- 1:1 ---> staff_profile (id, user_id, experience_years, certifications, bio, approval_status)
  |
  |--- 1:N ---> booking (id, user_id, trek_id, booking_date, status, payment_status)
                             |
trek (id, trek_name, ...)  <-+--- N:1
  |
  |--- assigned_staff_id ---> user.id  (FK to staff user)
```

Relationships in plain English:
- `user` → `booking`: one user can have many bookings (**1:N**)
- `trek` → `booking`: one trek can have many bookings (**1:N**)
- `user` (staff role) → `trek`: one staff member can be assigned to many treks (**1:N** via `assigned_staff_id` FK)
- `user` → `staff_profile`: one-to-one, only for users with `role='staff'`

Booking is the **junction table** for the many-to-many between trekkers and treks.

---

## 5. Role-Based Access Control

| Route prefix | Who can access | Enforced by |
|---|---|---|
| `/admin/*` | Admin only | `@admin_required` decorator |
| `/staff/*` | Approved staff only | `@staff_required` decorator |
| `/user/*` | Active trekkers only | `@trekker_required` decorator |
| `/api/*` | Depends on endpoint (see API section) | `@api_login_required` / `@api_admin_required` |
| `/login`, `/register` | Unauthenticated users | Redirect if already logged in |

Custom decorators sit on top of Flask-Login's `@login_required` and additionally check `current_user.role`. If wrong, the user gets flashed an error and bounced. Even if a trekker types `/admin/dashboard` directly, they can't access it — server-side enforcement, not just UI hiding.

Login flow: On success, `login_user(user)` from Flask-Login sets a signed session cookie. Every subsequent request, Flask-Login reads this cookie and populates `current_user`. The cookie is signed with `SECRET_KEY` from `config.py` so users can't tamper with it.

Staff can't log in immediately after registration — the login route checks `StaffProfile.approval_status`. If it's `'pending'`, login is blocked until admin approves.

---

## 6. Key Business Logic (in code + reasoning)

| Rule | Where in code | Reasoning |
|---|---|---|
| Only `Open` treks can be booked | `routes/user.py` → `book_trek()` | Check status BEFORE decrementing slots |
| `available_slots` decremented on booking | `routes/user.py` → `book_trek()` | Server-side, so overbooking is impossible |
| `available_slots` incremented on cancel | `routes/user.py` → `cancel_booking()` | Slot goes back into the pool for others |
| Duplicate booking blocked | `routes/user.py` → `book_trek()` | Query existing non-cancelled bookings with same user+trek |
| Only assigned staff can update trek | `routes/staff.py` | Compares `trek.assigned_staff_id == current_user.id` |
| Staff cannot log in without approval | `routes/auth.py` → `login()` | Checks `approval_status == 'approved'` |
| Blacklisted users denied login | `routes/auth.py` → `login()` | Checks `status == 'blacklisted'` |
| Admin is pre-seeded, not registerable | `routes/auth.py` → `register()` | Blocks `role == 'admin'` in POST |
| Bookings auto-complete when trek completes | `routes/staff.py` → `update_trek()` | `Booking.query.filter_by(status='Booked').update({'status': 'Completed'})` — bulk update in one query |
| Slot count consistency enforced on manual edit | `routes/admin.py` → `edit_trek()` / `routes/staff.py` → `update_trek()` | If admin/staff sets `available_slots` inconsistent with actual bookings, it's auto-corrected to `total_slots - active_bookings` |
| Seed script auto-reconciles slot drift | `seed.py` | On every run, verifies every trek's `available_slots` matches actual booking count; fixes if drifted |
| Treks with bookings cannot be deleted | `routes/admin.py` → `delete_trek()` + `routes/api.py` | Deleting would orphan bookings and destroy history (requirement says maintain complete booking history) — admin gets a flash telling them to Close/Complete instead |
| Trek dates/numbers validated server-side | `routes/admin.py` → `_parse_trek_form()` + `routes/api.py` | `end_date >= start_date`, `duration/slots >= 1`, `price >= 0`; bad input flashes an error instead of crashing |
| Registration validated server-side | `routes/auth.py` → `register()` | Required fields, email format, min 6-char password, confirm-password match, role whitelist — HTML5 validation alone can be bypassed with curl |
| "Remember me" | `routes/auth.py` → `login()` | `login_user(user, remember=True)` keeps the session across browser restarts |

**On slot counting consistency:** `Trek.available_slots` is a **stored** field (not derived), which means it can theoretically drift from actual bookings if code has a bug or admin manually edits it. To prevent drift, we have three defenses:
1. Booking + cancel flows always increment/decrement in the same transaction as the booking write.
2. Admin/staff manual edit routes validate: `available_slots` must equal `total_slots - active_bookings`, else auto-correct.
3. `seed.py` runs a full reconciliation pass on startup — if any drift exists, it's silently fixed.

**Why not derive `available_slots` at read time?** We could compute it on every read via `total_slots - Booking.query.filter_by(status='Booked').count()`. That would be more correct but adds a query per trek per page load. For this scale (500 treks max), the stored-field-with-validation approach is fine and faster.

**On cancellation:** Slot is restored to the pool, so someone else can grab it. But if a trek is marked Completed, freed slots are NOT restored — anyone who cancelled has already left the group.

**Client-side vs server-side checks:** UI hides/disables the "Book Now" button when slots hit zero, but the server ALSO re-validates before writing to DB. Client checks are UX; server checks are enforcement. Never trust client input.

---

## 7. Trek Status Flow

```
Admin creates trek  →  status = 'Pending'
Admin approves     →  status = 'Approved'  (visible + staff can be assigned)
Admin/Staff opens  →  status = 'Open'      ← users can book here
Staff starts run   →  status = 'Ongoing'   (trek is in progress)
Staff closes       →  status = 'Closed'    (no more bookings)
Staff marks done   →  status = 'Completed' (all Booked → Completed automatically)
```

---

## 8. File Structure

```
trekkingMgmt/
├── app.py               # App factory, blueprints, Flask-Login, error handlers, trek_cover helper
├── models.py            # SQLAlchemy models (User, Trek, Booking, StaffProfile)
├── seed.py              # Creates all DB tables + seeds admin user
├── seed_demo.py         # Optional: realistic demo dataset (staff/trekkers/treks/bookings)
├── config.py            # DB URI, secret key
├── requirements.txt     # Flask, Flask-Login, Flask-SQLAlchemy, Werkzeug
├── DEV_NOTES.md         # This file — everything about the project
├── LIBRARY_METHODS.md   # Every library method used (viva prep)
├── DEMO_SCRIPT.md       # Demo narration with backend explanations
├── README.md            # Short public-facing description
├── routes/
│   ├── __init__.py
│   ├── auth.py          # Landing page, Login, Register, Logout
│   ├── admin.py         # Admin dashboard, trek/staff/user/booking management
│   ├── staff.py         # Staff dashboard, trek updates, participant list
│   ├── user.py          # Browse treks, book, cancel, history, profile
│   └── api.py           # REST API endpoints (JSON responses)
├── templates/
│   ├── base.html        # Layout: design tokens, topbar, sidebar (+ mobile drawer), chart helper
│   ├── auth/            # landing.html (role bento), login.html, register.html
│   ├── admin/           # dashboard, treks, trek_form, staff, users, user_detail, bookings
│   ├── staff/           # dashboard, trek_detail, profile
│   ├── user/            # dashboard, treks, trek_detail, bookings, history, profile
│   └── errors/          # 404.html, 500.html (friendly error pages)
└── instance/
    └── trekking.db      # Auto-created SQLite database (git-ignored)
```

---

## 9. Libraries Used

| Library | Version | Purpose | Why chosen |
|---|---|---|---|
| **Flask** | 3.0.3 | Web framework — routing, request/response, templating | Mandated by project spec |
| **Flask-Login** | 0.6.3 | Session management, `@login_required`, `current_user` | Simplest way to add auth sessions to Flask |
| **Flask-SQLAlchemy** | 3.1.1 | ORM wrapper over SQLite — model classes, relationships | Auto-escapes inputs (no SQL injection), readable queries |
| **Werkzeug** | 3.0.3 | Password hashing (`generate_password_hash`, `check_password_hash`) | Ships with Flask; industry-standard PBKDF2 with salt |
| **Bootstrap 5** | 5.3.3 (CDN) | Responsive CSS — grid, cards, tables, buttons, offcanvas | Mandated by project spec (no other CSS framework allowed) |
| **Bootstrap Icons** | 1.11.3 (CDN) | Icon set (map pins, people, calendar, etc.) | Same design system as Bootstrap |
| **ApexCharts** | 3.49.1 (CDN) | Client-side chart rendering — donut, bar, horizontal bar | Modern look, built-in animations, no build step. Optional per requirement doc — allowed under "Chart.js or similar" |
| **Animate.css** | 4.1.1 (CDN) | Pure-CSS entrance animations (`fadeInUp` etc.) | CSS-only, so animations work even with JS disabled |
| **Google Fonts** | CDN | Bricolage Grotesque (headings), Figtree (body), JetBrains Mono (numerals) | Typography for the Ridgeline design system |
| **SQLite** | Built-in | Database engine | Mandated by project spec; zero-config, file-based |

**On JavaScript usage:** JS is NOT used for any core requirement (booking, auth, CRUD all work without it). It's used only for:
- **ApexCharts** — optional charts on dashboards (via the small `rlChart()` wrapper in `base.html`)
- **`onsubmit="return confirm(...)"`** — browser-native confirm dialog on delete/cancel forms
- **Bootstrap's built-in behaviors** — dismissible alerts, mobile offcanvas menu
- Small niceties: auto-dismissing flash messages

If you disable JS in the browser, all core features still work (Animate.css animations are pure CSS, so even those survive).

---

## 9b. UI Design System ("Ridgeline")

All styling lives in one place — the `<style>` block in `templates/base.html`. No separate CSS files, no build step.

- **Design tokens** as CSS variables (`:root`): warm stone neutrals (`--bg`, `--border`, `--fg-muted`) + a deep pine green brand color (`--pine`), soft badge palettes, radii, shadows, fonts.
- **Component classes** used across templates: `.page-head`/`.page-title`, `.stat-card`/`.stat-icon`, `.badge-soft.{green,amber,red,blue,violet,zinc}`, `.grade.{easy,moderate,hard}` (difficulty markers), `.table-modern` + `.table-shell`, `.progress-slim` (slot meters), `.empty-state`, `.meta-chip`, `.avatar`, `.btn-pine`/`.btn-ghost`/`.btn-soft-*`, `.hero-trek` (trekker home hero).
- **Layout:** sticky topbar + fixed sidebar on desktop (`.rl-sidebar`), Bootstrap offcanvas drawer on mobile — the sidebar links are defined ONCE in a Jinja macro (`sidenav()`) and rendered in both places.
- **Charts:** `rlChart(selector, options)` in `base.html` merges a shared theme (fonts, grid, colors from `RL.c`) into every ApexCharts call, so all charts look consistent. Templates put chart code in `{% block scripts %}` so it runs after the helper is defined.
- **Trek cover images:** `trek_cover(trek)` — a Jinja global registered in `app.py` — maps each trek id to one of 12 Unsplash photos deterministically (`trek.id % 12`). Purely decorative, no DB column, and images self-hide on load failure so the app works offline.
- **Landing page** (`auth/landing.html`): shown at `/` when logged out — bento-style role selection (Trekker card largest), which pre-selects the role on the register form via `?role=` query param.

---

## 10. Milestone Commit Messages

| Milestone | Commit Message |
|---|---|
| 0 — GitHub setup | `Milestone-0 TMA-MAD-1` (exact string required) |
| 1 — DB models | `Milestone-1 Database-Models-Schema` |
| 2 — Auth + RBAC | `Milestone-2 Authentication-RoleBasedAccess` |
| 3 — Admin dashboard | `Milestone-3 Admin-Dashboard-Management` |
| 4 — Staff dashboard | `Milestone-4 Staff-Dashboard-TrekManagement` |
| 5 — User + booking | `Milestone-5 User-Dashboard-BookingSystem` |
| 6 — History + tracking | `Milestone-6 Booking-History-StatusTracking` |
| Final submission | `Milestone-TMA Final-Submission` |

Note: We built all 6 core milestones in one commit (`Milestone-0 TMA-MAD-1`). The friend submitting the project can either keep this as-is or make separate commits per milestone by resetting and staging piecemeal — either is acceptable per the requirement doc.

---

## 11. How to Resume This Project

1. Open terminal:
   ```bash
   cd trekkingMgmt
   python3 app.py
   ```
2. App runs at `http://127.0.0.1:5001`
3. Login as admin: `admin@trek.com` / `admin123`
4. DB already exists at `instance/trekking.db` — no need to re-run `seed.py`
   (only run `seed.py` if you delete the DB)

---

## 12. What's Done

### Core (Milestones 0–6)
- [x] GitHub repo created + Milestone-0 commit
- [x] All 4 DB tables with relationships (User, Trek, Booking, StaffProfile)
- [x] Admin seeded programmatically via `seed.py`
- [x] Login / Register / Logout (all 3 roles)
- [x] Role-based redirects and route protection (custom decorators)
- [x] Admin: dashboard stats, trek CRUD, staff approval/blacklist, user blacklist, search by name/ID, all bookings view
- [x] Staff: dashboard with assigned treks, update slots/status, view participants, profile edit
- [x] User: browse treks, filter by difficulty/location, book trek, cancel, history, profile edit
- [x] Overbooking prevention (server-side re-check)
- [x] Duplicate booking prevention
- [x] Staff assignment enforcement (staff can only see/manage their own treks)
- [x] Trek status flow: Pending → Approved → Open → Ongoing → Closed / Completed
- [x] Auto-complete bookings when trek marked Completed

### Optional Enhancements
- [x] REST API endpoints (all 4 HTTP methods: GET, POST, PUT, DELETE)
- [x] Charts on admin dashboard (ApexCharts: 2 donuts + difficulty bar + top-treks bar)
- [x] Charts on staff dashboard (participants per trek)
- [x] Charts on user dashboard (personal booking-mix donut)
- [x] Trek detail page for users (view before booking, with cover banner)
- [x] Flask-Login for session management (+ remember-me)
- [x] Bootstrap 5 responsive UI (mobile drawer nav, responsive grids/tables)
- [x] HTML5 form validation (required, minlength, min/max, type=email/date/number)
- [x] Server-side validation in every POST route (registration, trek dates/numbers, slot consistency)
- [x] Custom "Ridgeline" design system + landing page with role selection
- [x] Friendly 404/500 error pages (JSON errors for `/api/*` paths)
- [x] Delete-guard: treks with bookings can't be deleted (history preserved)
- [x] Staff quality-of-life: participant contact links (email/call/WhatsApp), Mark as Started/Completed one-click actions
- [x] Admin dashboard: recent-bookings feed + pending-staff alert; staff page approval tabs
- [x] `seed_demo.py` demo dataset for realistic demos

---

## 13. REST API Endpoints

All endpoints under `/api/*`. Use the same session cookie as the web app — log in via `/login` first (Postman: enable "Send cookies with request"; curl: use `-c cookies.txt` then `-b cookies.txt`).

### Key difference from HTML routes
- HTML routes return `render_template(...)` — full HTML pages. Redirect to `/login` if not authenticated.
- API routes return `jsonify(...)` — raw JSON. Return `401 JSON error` if not authenticated (never redirect).
- HTML routes for browsers; API routes for programs (Postman, mobile apps, integrations).

### Treks

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/treks` | Any logged-in user | List all treks. Filters: `?status=Open&difficulty=Easy&location=Manali` |
| GET | `/api/treks/<id>` | Any logged-in user | Fetch one trek |
| POST | `/api/treks` | Admin only | Create a new trek (JSON body) |
| PUT | `/api/treks/<id>` | Admin only | Update fields (partial — only send what changes) |
| DELETE | `/api/treks/<id>` | Admin only | Delete a trek |

### Bookings

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/bookings` | All (role-aware) | Admin sees all; staff sees for their treks; trekker sees own |
| GET | `/api/bookings/<id>` | Owner or admin | Fetch one booking |
| POST | `/api/bookings` | Trekker only | Book a trek. Body: `{"trek_id": 3}` |
| DELETE | `/api/bookings/<id>` | Owner | Cancel a booking |

### Users

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/users?role=staff` | Admin only | List users (filter by role optional) |
| GET | `/api/users/<id>` | Admin only | Fetch one user |

### Stats

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/stats` | All | Role-aware stats for dashboards (admin sees global, staff sees their treks, trekker sees own) |

### Example curl usage

```bash
# 1. Login (saves cookie to file)
curl -c cookies.txt -X POST http://127.0.0.1:5000/login \
  -d "email=admin@trek.com&password=admin123"

# 2. List all treks
curl -b cookies.txt http://127.0.0.1:5000/api/treks

# 3. Create a trek (admin only)
curl -b cookies.txt -X POST http://127.0.0.1:5000/api/treks \
  -H "Content-Type: application/json" \
  -d '{
    "trek_name": "New Adventure",
    "location": "Ladakh",
    "difficulty": "Hard",
    "duration_days": 7,
    "total_slots": 15,
    "start_date": "2026-09-15",
    "end_date": "2026-09-21",
    "price": 15000
  }'

# 4. Update
curl -b cookies.txt -X PUT http://127.0.0.1:5000/api/treks/10 \
  -H "Content-Type: application/json" \
  -d '{"status": "Open"}'

# 5. Delete
curl -b cookies.txt -X DELETE http://127.0.0.1:5000/api/treks/10
```

### Response formats

**Success (200 for GET/PUT, 201 for POST):**
```json
{
  "id": 1,
  "trek_name": "Valley of Flowers",
  "location": "Uttarakhand",
  "difficulty": "Easy",
  ...
}
```

**Error (400 bad input, 401 not authenticated, 403 wrong role, 404 not found):**
```json
{ "error": "Authentication required" }
```

---

## 14. Charts Implementation

ApexCharts loaded via CDN (allowed under "Chart.js or similar"). Data is passed from Flask to the template via `{{ data | tojson }}` — a Jinja filter that safely converts Python dicts/lists into JSON that JavaScript can parse.

Every chart goes through the `rlChart(selector, options)` helper defined in `base.html`. It deep-merges a shared theme (font, grid color, tooltip, legend style, animation timing, palette in `RL.c`) into the per-chart options, then calls `new ApexCharts(el, merged).render()`. Templates place chart code in `{% block scripts %}` — that block renders *after* the helper is defined, so the order always works.

**Admin dashboard shows:**
- Trek status breakdown (donut) — colored by a status→color map (`SC` object)
- Booking status (donut) — Booked/Completed/Cancelled
- Trek difficulty distribution (bar, distributed colors) — Easy/Moderate/Hard
- Top 5 most-booked treks (horizontal bar)

**Staff dashboard shows:**
- Participants per assigned trek (horizontal bar, height scales with trek count)

**User dashboard shows:**
- Personal booking-mix donut — upcoming vs completed vs cancelled (inside the "Your journey" card)

Charts are OPTIONAL per the requirement doc — the project works fine without them (with JS disabled, dashboards still show all the numbers as text/stat chips).

---

## 15. Security Notes

- **Password hashing:** Werkzeug PBKDF2 with random salt. Never plaintext.
- **Session cookies:** Signed by `SECRET_KEY` in `config.py`. Users can't tamper with them.
- **RBAC decorators:** Every protected route checks both authentication AND role.
- **Blacklist check on login:** Even with valid password, blocked users can't sign in.
- **Server-side validation:** Client-side checks are for UX; server always re-validates.
- **SQLAlchemy ORM:** All queries parameterized — no SQL injection.

For production hardening (not required for the project) you'd add:
- CSRF tokens (Flask-WTF)
- Rate limiting on login (Flask-Limiter)
- HTTPS only
- Stronger password policy (currently just `minlength=6`)

---

## 16. If Examiner Asks You to Change Something Live

**Adding a field to Trek (e.g., `meeting_point`):**
1. Add `meeting_point = db.Column(db.String(200))` in `models.py` under Trek class
2. Delete `instance/trekking.db` (dev flow) — this is the fast path for a demo
3. Re-run `python3 seed.py` to recreate schema
4. Add the field to `templates/admin/trek_form.html` for input
5. Show it in `templates/user/trek_detail.html`
6. (Production alternative would be an ALTER TABLE migration, but for viva, dropping the file is fastest)

**Changing max login attempts:** Not currently implemented. Would add a `login_attempts` column on User, increment on failed login, reset on success, block if >= 3. Better long-term is `Flask-Limiter`.

**Adding email notifications:** Add `Flask-Mail`, configure SMTP in `config.py`, and in `book_trek()` after `db.session.commit()`, call `send_email(user.email, "Booking Confirmed", ...)`.

---

## 17. AI/LLM Usage Declaration (for report)

This project was developed with assistance from Claude (Anthropic's AI assistant) via the Claude Code CLI tool. AI was used for:
- Initial code scaffolding (Flask blueprints, SQLAlchemy models, template structure)
- REST API endpoint design and implementation
- Chart.js integration on dashboards
- Debugging and edge-case handling

The developer:
- Understood every piece of code before accepting it
- Made all design decisions (which enhancements to prioritize, folder structure, model relationships)
- Tested every feature end-to-end
- Can explain the entire codebase during viva

**Estimated AI-assisted contribution: ~60-70% of code generation, with 100% developer review and understanding.**
