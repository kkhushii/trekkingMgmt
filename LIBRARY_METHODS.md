# Library Methods Reference — Viva Prep

Every library method used in this project, what it does, and extra methods the
examiner might ask you to add live. Organised by library.

---

## 1. Flask (core)

### Methods/functions USED in this project

| What | Used as | What it does |
|---|---|---|
| `Flask(__name__)` | `app.py` | Creates the Flask application object |
| `app.config.from_object(Config)` | `app.py` | Loads settings from the Config class |
| `app.register_blueprint(bp, url_prefix=...)` | `app.py` | Plugs a route file (blueprint) into the app |
| `app.run(debug=True, port=5001)` | `app.py` | Starts the dev server |
| `Blueprint('auth', __name__)` | every route file | Groups related routes into a module |
| `@bp.route('/path', methods=['GET','POST'])` | everywhere | Maps a URL to a function |
| `render_template('file.html', key=value)` | routes | Renders a Jinja2 template with data → HTML |
| `redirect(url_for('auth.login'))` | routes | Sends the browser to another route |
| `url_for('admin.dashboard')` | routes + templates | Builds a URL from a route's function name |
| `flash('message', 'category')` | routes | Queues a one-time message shown on next page |
| `request.form['email']` / `request.form.get('x')` | routes | Reads submitted form data (POST) |
| `request.args.get('q')` | routes | Reads URL query parameters (`?q=...`) |
| `request.get_json()` | `api.py` | Parses JSON body of an API request |
| `jsonify({...})` | `api.py` | Converts a Python dict → JSON response |
| `@app.errorhandler(404)` / `(500)` | `app.py` | Custom error pages; returns JSON instead for `/api/*` paths (checks `request.path`) |
| `app.jinja_env.globals['trek_cover'] = fn` | `app.py` | Registers a Python function as a global callable in every template (used for trek cover images) |
| `os.makedirs(path, exist_ok=True)` | `app.py` | Auto-creates the `instance/` folder so fresh clones run without setup |

### Extra Flask things you might be asked to add
| What | Syntax | Use case |
|---|---|---|
| `session['key'] = val` | `from flask import session` | Store small data in the user's session |
| `abort(404)` | `from flask import abort` | Stop and return an error code |
| `make_response(...)` | `from flask import make_response` | Custom response (set cookies/headers) |
| `@app.errorhandler(404)` | decorator | Custom error page |
| `request.method` | inside a route | Check if GET or POST manually |
| `request.files['x']` | file upload forms | Handle uploaded files |
| `send_file(path)` | `from flask import send_file` | Serve a file for download |

---

## 2. Flask-SQLAlchemy (database ORM)

### Setup methods USED

| What | Used as | What it does |
|---|---|---|
| `SQLAlchemy()` | `models.py` | Creates the `db` object |
| `db.init_app(app)` | `app.py` | Connects db to the Flask app |
| `db.Model` | `models.py` | Base class every table inherits from |
| `db.Column(db.Integer, ...)` | `models.py` | Defines a column |
| `db.String(150)`, `db.Integer`, `db.Text`, `db.Float`, `db.Date`, `db.DateTime`, `db.Boolean` | `models.py` | Column data types |
| `db.ForeignKey('user.id')` | `models.py` | Links a column to another table's key |
| `db.relationship('Booking', backref=...)` | `models.py` | Defines a navigable link between tables |
| `db.create_all()` | `seed.py` | Creates ALL tables from the models |
| `db.or_(cond1, cond2)` | `admin.py` search | SQL OR across conditions |

### Query methods USED (this is the big one for viva)

| Method | Example in code | What it does |
|---|---|---|
| `.query` | `User.query` | Starts a query on that table |
| `.filter_by(role='admin')` | keyword-based filter | WHERE role='admin' (simple equality) |
| `.filter(User.name.ilike('%x%'))` | expression-based filter | WHERE with complex conditions (LIKE, !=, etc.) |
| `.first()` | `...first()` | Return first match or None |
| `.all()` | `...all()` | Return list of all matches |
| `.get(id)` | `User.query.get(5)` | Fetch by primary key |
| `.get_or_404(id)` | `Trek.query.get_or_404(5)` | Fetch by PK, or auto-return 404 page |
| `.first_or_404()` | staff approval | First match or 404 |
| `.count()` | booking counts | Number of matching rows |
| `.order_by(Trek.start_date)` | listings | Sort results |
| `.order_by(Trek.created_at.desc())` | newest-first | Sort descending |
| `.join(Booking, ...)` | admin dashboard | Combine two tables |
| `.group_by(Trek.status)` | stats | Group rows for aggregation |
| `.limit(6)` | dashboard | Cap number of results |

### Write (session) methods USED

| Method | Example | What it does |
|---|---|---|
| `db.session.add(obj)` | new user/trek/booking | Stage an INSERT |
| `db.session.commit()` | after changes | Write staged changes to DB |
| `db.session.delete(obj)` | delete trek | Stage a DELETE |
| `db.session.flush()` | register (get id before commit) | Send to DB but don't finalise yet |
| `.update({'status': 'Completed'})` | bulk complete bookings | UPDATE many rows in one query |

### Column filter helpers (used inside filters)
| Helper | Example | Meaning |
|---|---|---|
| `.ilike('%x%')` | `User.name.ilike('%raj%')` | Case-insensitive LIKE (contains) |
| `.desc()` | `Trek.created_at.desc()` | Sort descending |
| `.in_(list)` | `Booking.trek_id.in_([1,2,3])` | WHERE IN a list |
| `==`, `!=` | `Booking.status != 'Cancelled'` | Equality / inequality |

### Aggregation (from `sqlalchemy import func`)
| What | Example | Use |
|---|---|---|
| `func.count(Trek.id)` | dashboard stats | COUNT() |
| `func.sum(...)`, `func.avg(...)`, `func.max(...)`, `func.min(...)` | not used yet, but askable | Other aggregates |

### Extra query things you might be asked to add
| What | Syntax | Use case |
|---|---|---|
| `.paginate(page=1, per_page=10)` | pagination | Split long lists into pages |
| `.filter(db.and_(...))` | AND conditions | Combine multiple must-match filters |
| `.distinct()` | unique values | Remove duplicates |
| `.offset(n)` | skip rows | Manual pagination |
| `.scalar()` | single value | Get one value (e.g. a count) directly |

---

## 3. Flask-Login (authentication)

### Methods USED

| What | Used as | What it does |
|---|---|---|
| `LoginManager()` | `app.py` | Creates the login manager |
| `login_manager.init_app(app)` | `app.py` | Connects it to the app |
| `login_manager.login_view = 'auth.login'` | `app.py` | Where to redirect if not logged in |
| `@login_manager.user_loader` | `app.py` | Tells Flask-Login how to load a user from session |
| `UserMixin` | `models.py` (User inherits it) | Gives User the methods Flask-Login needs (`is_authenticated`, `get_id`, etc.) |
| `login_user(user, remember=...)` | `auth.py` login | Logs the user in (sets session cookie); `remember=True` (the "Remember me" checkbox) keeps the session across browser restarts |
| `logout_user()` | `auth.py` logout | Logs the user out |
| `@login_required` | protected routes | Blocks access if not logged in |
| `current_user` | everywhere | The currently logged-in user object |
| `current_user.is_authenticated` | templates + routes | True if logged in |

### `UserMixin` gives your User these (automatically)
- `is_authenticated` — True if logged in
- `is_active` — True unless disabled
- `is_anonymous` — True for guests
- `get_id()` — returns the user's id for the session

### Extra Flask-Login things you might be asked to add
| What | Syntax | Use case |
|---|---|---|
| `login_user(user, remember=True)` | remember-me | Keep user logged in after browser close |
| `@fresh_login_required` | sensitive actions | Require a recent login |
| `login_manager.unauthorized()` | custom handling | Override the "not logged in" behavior |

---

## 4. Werkzeug (security — password hashing)

### Methods USED

| What | Used as | What it does |
|---|---|---|
| `generate_password_hash(pw, method='pbkdf2:sha256')` | register + seed + profile password change | Hashes a password (PBKDF2-SHA256 + random salt) before storing. Method is pinned because Werkzeug's default (`scrypt`) is missing on some Python builds |
| `check_password_hash(hash, 'pw')` | login | Verifies a plain password against the stored hash → True/False |

**Key viva point:** passwords are NEVER stored as plain text. Even if the DB leaks, hashes can't be reversed. Every hash is different because of the random salt, but `check_password_hash` still verifies correctly.

### Extra Werkzeug things you might be asked about
| What | Syntax | Use case |
|---|---|---|
| `secure_filename(name)` | `from werkzeug.utils import secure_filename` | Sanitise uploaded filenames |

---

## 5. Jinja2 (templating — used inside `templates/*.html`)

### Syntax USED
| Syntax | Example | Meaning |
|---|---|---|
| `{{ variable }}` | `{{ trek.trek_name }}` | Print a value |
| `{% if %}...{% endif %}` | status badges | Conditional |
| `{% for x in list %}...{% endfor %}` | trek cards | Loop |
| `{% extends 'base.html' %}` | every page | Inherit a base layout |
| `{% block content %}...{% endblock %}` | page bodies | Fill a section of the base |
| `{{ url_for('admin.treks') }}` | links | Generate URLs |
| `{{ data | tojson }}` | charts | Convert Python data → JSON for JS |
| `{% set x = ... %}` | dashboard | Define a template variable |
| `{% macro sidenav() %}` | `base.html` | Reusable template function — the sidebar nav is defined once and rendered in both the desktop rail and the mobile drawer |
| filters: `| length`, `| selectattr`, `| map(attribute=...)`, `| sort(attribute=...)`, `| first`, `| sum`, `| list`, `| lower`, `| round`, `| join` | dashboards + tables | Transform data in template (e.g. next upcoming trek = active bookings sorted by start date, first item) |
| `{{ trek.start_date.strftime('%d %b %Y') }}` | dates | Format a Python date inside the template |
| `{{ '{:,.0f}'.format(trek.price) }}` | prices | Thousands-separated price display (₹8,500) |

### Extra Jinja2 filters you might be asked to use
| Filter | Example | Use |
|---|---|---|
| `| default('N/A')` | `{{ x | default('N/A') }}` | Fallback if empty |
| `| upper` / `| lower` | text case | |
| `| round(2)` | numbers | Round decimals |
| `| truncate(50)` | long text | Cut off long strings |
| `{% elif %}` | multi-branch | Extra conditions |

---

## 6. Frontend libraries (CDN — no build step)

### ApexCharts (charts)
| What | Used as | What it does |
|---|---|---|
| `new ApexCharts(el, options)` | inside `rlChart()` in `base.html` | Creates a chart bound to a DOM element |
| `.render()` | same | Draws the chart (with built-in animation) |
| `rlChart('#id', {...})` | every dashboard | OUR wrapper — deep-merges the shared Ridgeline theme (fonts, grid, palette `RL.c`) into the options, then renders |
| Chart types used | — | `donut` (status mixes), `bar` (difficulty, distributed colors), horizontal `bar` (top treks, participants) |
| Data flow | — | Flask → `{{ data \| tojson }}` in `{% block scripts %}` → JS object → series/labels |

### Animate.css (animations)
| What | Used as | What it does |
|---|---|---|
| `animate__animated animate__fadeInUp` | page heads, sections, cards | Pure-CSS entrance animation — works even with JS disabled |
| `.d1 … .d8` | our own utility classes in `base.html` | `animation-delay` stagger (0.05 s steps) so sections reveal in sequence |
| `--animate-duration` | `:root` in `base.html` | Global speed override (0.55 s) |

### Bootstrap 5 behaviors used
`offcanvas` (mobile sidebar drawer), dismissible alerts, grid/utilities. Everything else is our own CSS in `base.html` (design tokens + component classes — see DEV_NOTES §9b).

---

## 7. Quick "modify the code live" cheat-sheet

Common examiner requests and the exact method to reach for:

| "Add a field to Trek" | Add `db.Column(...)` in `models.py`, delete `instance/trekking.db`, re-run `seed.py` |
| "Show newest treks first" | `.order_by(Trek.created_at.desc())` |
| "Count how many Hard treks" | `Trek.query.filter_by(difficulty='Hard').count()` |
| "Find treks in a location" | `Trek.query.filter(Trek.location.ilike('%manali%')).all()` |
| "Delete a booking" | `db.session.delete(booking); db.session.commit()` |
| "Get user by id or 404" | `User.query.get_or_404(id)` |
| "Prevent duplicate" | query with `.filter_by(...).first()`, check if not None |
| "Add pagination" | `.paginate(page=p, per_page=10)` |
| "Sort + limit top 5" | `.order_by(func.count(...).desc()).limit(5)` |
| "Sum of something" | `db.session.query(func.sum(Trek.price)).scalar()` |

---

## 8. The mental model (one paragraph)

- **Flask** routes browser requests to Python functions and returns responses.
- **Flask-SQLAlchemy** turns tables into Python classes; `.query` reads, `db.session.add/commit` writes.
- **Flask-Login** manages who is logged in via session cookies and `current_user`.
- **Werkzeug** hashes passwords so they're never stored in plain text.
- **Jinja2** fills HTML templates with data from the routes.
- **Bootstrap + our CSS tokens** style the pages; **ApexCharts** draws the dashboards; **Animate.css** adds entrance motion — all CDN, none of it required for core features.
