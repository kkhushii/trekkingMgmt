"""REST API — the single interface the Vue SPA talks to. Returns JSON only.

Auth is token-based: POST /api/login returns a token; the client sends it as
`Authorization: Bearer <token>`. Flask-Login's request_loader (see app.py) turns
that token back into `current_user`, so the decorators below work unchanged.
"""
import os
from functools import wraps
from datetime import datetime

from flask import Blueprint, jsonify, request, send_from_directory
from flask_login import current_user
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, Trek, Booking, StaffProfile
from extensions import cache

api_bp = Blueprint('api', __name__)
EXPORT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'exports')


# ── Auth decorators ───────────────────────────────────────────────────────────

def api_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated


def api_admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated


# ── Serializers ───────────────────────────────────────────────────────────────

def trek_to_dict(t):
    return {
        'id': t.id, 'trek_name': t.trek_name, 'location': t.location,
        'difficulty': t.difficulty, 'duration_days': t.duration_days,
        'total_slots': t.total_slots, 'available_slots': t.available_slots,
        'assigned_staff_id': t.assigned_staff_id,
        'assigned_staff_name': t.assigned_staff.name if t.assigned_staff else None,
        'status': t.status,
        'start_date': t.start_date.isoformat() if t.start_date else None,
        'end_date': t.end_date.isoformat() if t.end_date else None,
        'description': t.description, 'price': t.price,
        'created_at': t.created_at.isoformat() if t.created_at else None,
    }


def booking_to_dict(b):
    return {
        'id': b.id, 'user_id': b.user_id, 'user_name': b.user.name if b.user else None,
        'trek_id': b.trek_id, 'trek_name': b.trek.trek_name if b.trek else None,
        'booking_date': b.booking_date.isoformat() if b.booking_date else None,
        'status': b.status, 'payment_status': b.payment_status,
    }


def user_to_dict(u):
    d = {
        'id': u.id, 'name': u.name, 'email': u.email, 'role': u.role,
        'phone': u.phone, 'status': u.status,
        'created_at': u.created_at.isoformat() if u.created_at else None,
    }
    if u.role == 'staff':
        p = u.staff_profile
        d['approval_status'] = p.approval_status if p else None
        d['experience_years'] = p.experience_years if p else 0
        d['certifications'] = p.certifications if p else ''
        d['bio'] = p.bio if p else ''
    return d


# ── Auth endpoints ────────────────────────────────────────────────────────────

@api_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    role = data.get('role', 'trekker')
    phone = (data.get('phone') or '').strip()

    if not name or not email or not password:
        return jsonify({'error': 'name, email and password are required'}), 400
    if role not in ('trekker', 'staff'):
        return jsonify({'error': 'role must be trekker or staff'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 400

    user = User(name=name, email=email, password_hash=generate_password_hash(password),
                role=role, phone=phone, status='active')
    db.session.add(user)
    db.session.flush()
    if role == 'staff':
        db.session.add(StaffProfile(user_id=user.id, approval_status='pending'))
    db.session.commit()

    msg = ('Registration successful. Await admin approval before logging in.'
           if role == 'staff' else 'Registration successful. You can now log in.')
    return jsonify({'message': msg}), 201


@api_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid email or password'}), 401
    if user.status == 'blacklisted':
        return jsonify({'error': 'Your account has been blacklisted'}), 403
    if user.role == 'staff':
        p = StaffProfile.query.filter_by(user_id=user.id).first()
        if not p or p.approval_status != 'approved':
            return jsonify({'error': 'Your staff account is pending admin approval'}), 403

    token = user.generate_token()
    db.session.commit()
    return jsonify({'token': token, 'user': user_to_dict(user)})


@api_bp.route('/logout', methods=['POST'])
@api_login_required
def logout():
    current_user.token = None
    db.session.commit()
    return jsonify({'message': 'Logged out'})


@api_bp.route('/me', methods=['GET'])
@api_login_required
def me():
    return jsonify(user_to_dict(current_user))


@api_bp.route('/profile', methods=['PUT'])
@api_login_required
def update_profile():
    data = request.get_json() or {}
    if 'name' in data:
        current_user.name = (data['name'] or '').strip() or current_user.name
    if 'phone' in data:
        current_user.phone = (data['phone'] or '').strip()
    if data.get('new_password'):
        current_user.password_hash = generate_password_hash(data['new_password'])
    if current_user.role == 'staff' and current_user.staff_profile:
        p = current_user.staff_profile
        if 'experience_years' in data:
            p.experience_years = int(data['experience_years'] or 0)
        if 'certifications' in data:
            p.certifications = (data['certifications'] or '').strip()
        if 'bio' in data:
            p.bio = (data['bio'] or '').strip()
    db.session.commit()
    return jsonify(user_to_dict(current_user))


# ── Treks (cached reads) ──────────────────────────────────────────────────────

@api_bp.route('/treks', methods=['GET'])
@api_login_required
@cache.cached(timeout=60, query_string=True)
def list_treks():
    status = request.args.get('status')
    difficulty = request.args.get('difficulty')
    location = request.args.get('location')
    query = Trek.query
    if status:
        query = query.filter_by(status=status)
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    if location:
        query = query.filter(Trek.location.ilike(f'%{location}%'))
    treks = query.order_by(Trek.start_date).all()
    return jsonify({'count': len(treks), 'treks': [trek_to_dict(t) for t in treks]})


@api_bp.route('/treks/<int:trek_id>', methods=['GET'])
@api_login_required
def get_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    return jsonify(trek_to_dict(trek))


@api_bp.route('/treks', methods=['POST'])
@api_admin_required
def create_trek():
    data = request.get_json() or {}
    required = ['trek_name', 'location', 'difficulty', 'duration_days',
                'total_slots', 'start_date', 'end_date']
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'error': f'Missing fields: {missing}'}), 400
    if data['difficulty'] not in ('Easy', 'Moderate', 'Hard'):
        return jsonify({'error': 'difficulty must be Easy/Moderate/Hard'}), 400
    try:
        trek = Trek(
            trek_name=data['trek_name'].strip(), location=data['location'].strip(),
            difficulty=data['difficulty'], duration_days=int(data['duration_days']),
            total_slots=int(data['total_slots']), available_slots=int(data['total_slots']),
            start_date=datetime.strptime(data['start_date'], '%Y-%m-%d').date(),
            end_date=datetime.strptime(data['end_date'], '%Y-%m-%d').date(),
            description=(data.get('description') or '').strip(),
            price=float(data.get('price', 0) or 0),
            assigned_staff_id=data.get('assigned_staff_id') or None,
            status='Pending',
        )
        db.session.add(trek)
        db.session.commit()
        cache.clear()
        return jsonify(trek_to_dict(trek)), 201
    except (ValueError, KeyError) as e:
        return jsonify({'error': f'Invalid data: {e}'}), 400


@api_bp.route('/treks/<int:trek_id>', methods=['PUT'])
@api_admin_required
def update_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    data = request.get_json() or {}
    try:
        if 'trek_name' in data:        trek.trek_name = data['trek_name'].strip()
        if 'location' in data:         trek.location = data['location'].strip()
        if 'difficulty' in data:
            if data['difficulty'] not in ('Easy', 'Moderate', 'Hard'):
                return jsonify({'error': 'Invalid difficulty'}), 400
            trek.difficulty = data['difficulty']
        if 'duration_days' in data:    trek.duration_days = int(data['duration_days'])
        if 'total_slots' in data:      trek.total_slots = int(data['total_slots'])
        if 'available_slots' in data:  trek.available_slots = int(data['available_slots'])
        if 'start_date' in data:       trek.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
        if 'end_date' in data:         trek.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
        if 'description' in data:      trek.description = data['description']
        if 'price' in data:            trek.price = float(data['price'])
        if 'assigned_staff_id' in data: trek.assigned_staff_id = data['assigned_staff_id'] or None
        if 'status' in data:
            if data['status'] not in ('Pending', 'Approved', 'Open', 'Ongoing', 'Closed', 'Completed'):
                return jsonify({'error': 'Invalid status'}), 400
            trek.status = data['status']
            if data['status'] == 'Completed':
                Booking.query.filter_by(trek_id=trek.id, status='Booked').update({'status': 'Completed'})
        db.session.commit()
        cache.clear()
        return jsonify(trek_to_dict(trek))
    except (ValueError, KeyError) as e:
        return jsonify({'error': f'Invalid data: {e}'}), 400


@api_bp.route('/treks/<int:trek_id>', methods=['DELETE'])
@api_admin_required
def delete_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    db.session.delete(trek)
    db.session.commit()
    cache.clear()
    return jsonify({'message': f'Trek {trek_id} deleted'})


# ── Staff's own treks ─────────────────────────────────────────────────────────

@api_bp.route('/my-treks', methods=['GET'])
@api_login_required
def my_treks():
    if current_user.role != 'staff':
        return jsonify({'error': 'Staff only'}), 403
    treks = Trek.query.filter_by(assigned_staff_id=current_user.id).all()
    out = []
    for t in treks:
        d = trek_to_dict(t)
        d['booked_count'] = Booking.query.filter_by(trek_id=t.id, status='Booked').count()
        out.append(d)
    return jsonify({'treks': out})


@api_bp.route('/my-treks/<int:trek_id>', methods=['PUT'])
@api_login_required
def staff_update_trek(trek_id):
    if current_user.role != 'staff':
        return jsonify({'error': 'Staff only'}), 403
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    if trek.assigned_staff_id != current_user.id:
        return jsonify({'error': 'You are not assigned to this trek'}), 403

    data = request.get_json() or {}
    active = Booking.query.filter_by(trek_id=trek.id, status='Booked').count()
    if 'available_slots' in data:
        slots = int(data['available_slots'])
        max_allowed = trek.total_slots - active
        if slots < 0 or slots > max_allowed:
            return jsonify({'error': f'available_slots must be between 0 and {max_allowed}'}), 400
        trek.available_slots = slots
    if 'status' in data:
        if data['status'] not in ('Open', 'Ongoing', 'Closed', 'Completed'):
            return jsonify({'error': 'Invalid status'}), 400
        trek.status = data['status']
        if data['status'] == 'Completed':
            Booking.query.filter_by(trek_id=trek.id, status='Booked').update({'status': 'Completed'})
    db.session.commit()
    cache.clear()
    return jsonify(trek_to_dict(trek))


# ── Bookings ──────────────────────────────────────────────────────────────────

@api_bp.route('/bookings', methods=['GET'])
@api_login_required
def list_bookings():
    if current_user.role == 'admin':
        bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    elif current_user.role == 'staff':
        ids = [t.id for t in Trek.query.filter_by(assigned_staff_id=current_user.id).all()]
        bookings = Booking.query.filter(Booking.trek_id.in_(ids)).order_by(Booking.booking_date.desc()).all()
    else:
        bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.booking_date.desc()).all()
    return jsonify({'count': len(bookings), 'bookings': [booking_to_dict(b) for b in bookings]})


@api_bp.route('/bookings', methods=['POST'])
@api_login_required
def create_booking():
    if current_user.role != 'trekker':
        return jsonify({'error': 'Only trekkers can book'}), 403
    data = request.get_json() or {}
    trek_id = data.get('trek_id')
    if not trek_id:
        return jsonify({'error': 'trek_id required'}), 400
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    if trek.status != 'Open':
        return jsonify({'error': 'Trek is not open for booking'}), 400
    if trek.available_slots <= 0:
        return jsonify({'error': 'No available slots'}), 400
    existing = Booking.query.filter_by(user_id=current_user.id, trek_id=trek_id)\
        .filter(Booking.status != 'Cancelled').first()
    if existing:
        return jsonify({'error': 'You have already booked this trek'}), 400

    booking = Booking(user_id=current_user.id, trek_id=trek_id, status='Booked')
    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()
    cache.clear()
    return jsonify(booking_to_dict(booking)), 201


@api_bp.route('/bookings/<int:booking_id>', methods=['DELETE'])
@api_login_required
def cancel_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'error': 'Booking not found'}), 404
    if current_user.role != 'trekker' or booking.user_id != current_user.id:
        return jsonify({'error': 'Not authorised'}), 403
    if booking.status != 'Booked':
        return jsonify({'error': 'Only active bookings can be cancelled'}), 400
    booking.status = 'Cancelled'
    booking.trek.available_slots += 1
    db.session.commit()
    cache.clear()
    return jsonify({'message': 'Booking cancelled'})


# ── Users & staff management (admin) ──────────────────────────────────────────

@api_bp.route('/users', methods=['GET'])
@api_admin_required
def list_users():
    role = request.args.get('role')
    query = User.query
    if role:
        query = query.filter_by(role=role)
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({'count': len(users), 'users': [user_to_dict(u) for u in users]})


@api_bp.route('/users/<int:user_id>/blacklist', methods=['POST'])
@api_admin_required
def blacklist_user(user_id):
    u = User.query.get_or_404(user_id)
    u.status = 'blacklisted'
    u.token = None
    db.session.commit()
    return jsonify({'message': f'{u.name} blacklisted'})


@api_bp.route('/users/<int:user_id>/activate', methods=['POST'])
@api_admin_required
def activate_user(user_id):
    u = User.query.get_or_404(user_id)
    u.status = 'active'
    db.session.commit()
    return jsonify({'message': f'{u.name} reactivated'})


@api_bp.route('/staff', methods=['GET'])
@api_admin_required
def list_staff():
    staff = User.query.filter_by(role='staff').order_by(User.created_at.desc()).all()
    return jsonify({'count': len(staff), 'staff': [user_to_dict(u) for u in staff]})


@api_bp.route('/staff/<int:user_id>/approve', methods=['POST'])
@api_admin_required
def approve_staff(user_id):
    p = StaffProfile.query.filter_by(user_id=user_id).first()
    if not p:
        return jsonify({'error': 'Staff profile not found'}), 404
    p.approval_status = 'approved'
    User.query.get(user_id).status = 'active'
    db.session.commit()
    return jsonify({'message': 'Staff approved'})


@api_bp.route('/staff/<int:user_id>/reject', methods=['POST'])
@api_admin_required
def reject_staff(user_id):
    p = StaffProfile.query.filter_by(user_id=user_id).first()
    if not p:
        return jsonify({'error': 'Staff profile not found'}), 404
    p.approval_status = 'rejected'
    db.session.commit()
    return jsonify({'message': 'Staff rejected'})


@api_bp.route('/staff/<int:user_id>/blacklist', methods=['POST'])
@api_admin_required
def blacklist_staff(user_id):
    u = User.query.get_or_404(user_id)
    u.status = 'blacklisted'
    u.token = None
    p = StaffProfile.query.filter_by(user_id=user_id).first()
    if p:
        p.approval_status = 'blacklisted'
    db.session.commit()
    return jsonify({'message': f'{u.name} blacklisted'})


# ── Stats (dashboards) ────────────────────────────────────────────────────────

@api_bp.route('/stats', methods=['GET'])
@api_login_required
def stats():
    from sqlalchemy import func
    if current_user.role == 'admin':
        return jsonify({
            'total_treks': Trek.query.count(),
            'total_users': User.query.filter_by(role='trekker').count(),
            'total_staff': User.query.filter_by(role='staff').count(),
            'total_bookings': Booking.query.count(),
            'pending_staff': StaffProfile.query.filter_by(approval_status='pending').count(),
            'treks_by_status': dict(db.session.query(Trek.status, func.count(Trek.id)).group_by(Trek.status).all()),
            'bookings_by_status': dict(db.session.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all()),
            'treks_by_difficulty': dict(db.session.query(Trek.difficulty, func.count(Trek.id)).group_by(Trek.difficulty).all()),
        })
    elif current_user.role == 'staff':
        data = []
        for t in Trek.query.filter_by(assigned_staff_id=current_user.id).all():
            data.append({
                'trek_name': t.trek_name,
                'booked': Booking.query.filter_by(trek_id=t.id, status='Booked').count(),
                'completed': Booking.query.filter_by(trek_id=t.id, status='Completed').count(),
                'cancelled': Booking.query.filter_by(trek_id=t.id, status='Cancelled').count(),
            })
        return jsonify({'assigned_treks': data})
    else:
        my = Booking.query.filter_by(user_id=current_user.id).all()
        return jsonify({
            'total_bookings': len(my),
            'active': sum(1 for b in my if b.status == 'Booked'),
            'completed': sum(1 for b in my if b.status == 'Completed'),
            'cancelled': sum(1 for b in my if b.status == 'Cancelled'),
        })


# ── Batch job: CSV export (Celery + Redis) ────────────────────────────────────

@api_bp.route('/jobs/export', methods=['POST'])
@api_login_required
def export_bookings():
    """Trigger the Celery export task. Falls back to synchronous run if the
    broker is unreachable, so the feature still works without a worker."""
    from tasks import export_bookings_csv
    try:
        result = export_bookings_csv.delay(current_user.id)
        return jsonify({'job_id': result.id, 'mode': 'async'}), 202
    except Exception:
        out = export_bookings_csv(current_user.id)  # run task body inline
        return jsonify({'job_id': None, 'mode': 'sync', **out}), 200


@api_bp.route('/jobs/<job_id>', methods=['GET'])
@api_login_required
def job_status(job_id):
    from celery_app import celery
    res = celery.AsyncResult(job_id)
    payload = {'id': job_id, 'state': res.state}
    if res.ready():
        payload['result'] = res.result
    return jsonify(payload)


@api_bp.route('/jobs/download/<path:filename>', methods=['GET'])
@api_login_required
def download_export(filename):
    return send_from_directory(EXPORT_DIR, filename, as_attachment=True)
