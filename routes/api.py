"""
REST API endpoints — return JSON, not HTML.
All endpoints under /api/* prefix.

Auth: Uses the same Flask-Login session cookies as the web app.
      If not authenticated → 401 JSON response (not a redirect).
"""
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime
from models import db, User, Trek, Booking, StaffProfile

api_bp = Blueprint('api', __name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def api_login_required(f):
    """Like @login_required but returns 401 JSON instead of redirecting."""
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


def trek_to_dict(t):
    return {
        'id': t.id,
        'trek_name': t.trek_name,
        'location': t.location,
        'difficulty': t.difficulty,
        'duration_days': t.duration_days,
        'total_slots': t.total_slots,
        'available_slots': t.available_slots,
        'assigned_staff_id': t.assigned_staff_id,
        'assigned_staff_name': t.assigned_staff.name if t.assigned_staff else None,
        'status': t.status,
        'start_date': t.start_date.isoformat() if t.start_date else None,
        'end_date': t.end_date.isoformat() if t.end_date else None,
        'description': t.description,
        'price': t.price,
        'created_at': t.created_at.isoformat() if t.created_at else None,
    }


def booking_to_dict(b):
    return {
        'id': b.id,
        'user_id': b.user_id,
        'user_name': b.user.name if b.user else None,
        'trek_id': b.trek_id,
        'trek_name': b.trek.trek_name if b.trek else None,
        'booking_date': b.booking_date.isoformat() if b.booking_date else None,
        'status': b.status,
        'payment_status': b.payment_status,
    }


def user_to_dict(u):
    return {
        'id': u.id,
        'name': u.name,
        'email': u.email,
        'role': u.role,
        'phone': u.phone,
        'status': u.status,
        'created_at': u.created_at.isoformat() if u.created_at else None,
    }


# ── Treks Endpoints ──────────────────────────────────────────────────────────

@api_bp.route('/treks', methods=['GET'])
@api_login_required
def list_treks():
    """GET /api/treks — list all treks (with optional filters)."""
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
    return jsonify({
        'count': len(treks),
        'treks': [trek_to_dict(t) for t in treks]
    })


@api_bp.route('/treks/<int:trek_id>', methods=['GET'])
@api_login_required
def get_trek(trek_id):
    """GET /api/treks/<id> — fetch a single trek."""
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    return jsonify(trek_to_dict(trek))


@api_bp.route('/treks', methods=['POST'])
@api_admin_required
def create_trek():
    """POST /api/treks — create a new trek. Admin only.

    Body (JSON): trek_name, location, difficulty, duration_days,
                 total_slots, start_date (YYYY-MM-DD), end_date (YYYY-MM-DD),
                 description (optional), price (optional), assigned_staff_id (optional)
    """
    data = request.get_json() or {}

    required = ['trek_name', 'location', 'difficulty', 'duration_days',
                'total_slots', 'start_date', 'end_date']
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({'error': f'Missing fields: {missing}'}), 400

    if data['difficulty'] not in ('Easy', 'Moderate', 'Hard'):
        return jsonify({'error': 'difficulty must be Easy/Moderate/Hard'}), 400

    try:
        if int(data['duration_days']) < 1 or int(data['total_slots']) < 1:
            return jsonify({'error': 'duration_days and total_slots must be at least 1'}), 400
        if float(data.get('price', 0)) < 0:
            return jsonify({'error': 'price cannot be negative'}), 400
        if datetime.strptime(data['end_date'], '%Y-%m-%d') < datetime.strptime(data['start_date'], '%Y-%m-%d'):
            return jsonify({'error': 'end_date cannot be before start_date'}), 400

        trek = Trek(
            trek_name=data['trek_name'].strip(),
            location=data['location'].strip(),
            difficulty=data['difficulty'],
            duration_days=int(data['duration_days']),
            total_slots=int(data['total_slots']),
            available_slots=int(data['total_slots']),
            start_date=datetime.strptime(data['start_date'], '%Y-%m-%d').date(),
            end_date=datetime.strptime(data['end_date'], '%Y-%m-%d').date(),
            description=data.get('description', '').strip(),
            price=float(data.get('price', 0)),
            assigned_staff_id=data.get('assigned_staff_id'),
            status='Pending'
        )
        db.session.add(trek)
        db.session.commit()
        return jsonify(trek_to_dict(trek)), 201
    except (ValueError, KeyError) as e:
        return jsonify({'error': f'Invalid data: {e}'}), 400


@api_bp.route('/treks/<int:trek_id>', methods=['PUT'])
@api_admin_required
def update_trek(trek_id):
    """PUT /api/treks/<id> — update a trek. Admin only. Only sends fields to change."""
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404

    data = request.get_json() or {}
    try:
        if 'trek_name' in data:      trek.trek_name = data['trek_name'].strip()
        if 'location' in data:       trek.location = data['location'].strip()
        if 'difficulty' in data:
            if data['difficulty'] not in ('Easy', 'Moderate', 'Hard'):
                return jsonify({'error': 'Invalid difficulty'}), 400
            trek.difficulty = data['difficulty']
        if 'duration_days' in data:  trek.duration_days = int(data['duration_days'])
        if 'total_slots' in data:    trek.total_slots = int(data['total_slots'])
        if 'available_slots' in data: trek.available_slots = int(data['available_slots'])
        if 'start_date' in data:     trek.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
        if 'end_date' in data:       trek.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
        if 'description' in data:   trek.description = data['description']
        if 'price' in data:          trek.price = float(data['price'])
        if 'assigned_staff_id' in data: trek.assigned_staff_id = data['assigned_staff_id']
        if 'status' in data:
            if data['status'] not in ('Pending','Approved','Open','Ongoing','Closed','Completed'):
                return jsonify({'error': 'Invalid status'}), 400
            trek.status = data['status']

        # Validate the resulting state before committing
        if trek.duration_days < 1 or trek.total_slots < 1 or trek.available_slots < 0:
            db.session.rollback()
            return jsonify({'error': 'duration/slots must be positive'}), 400
        if (trek.price or 0) < 0:
            db.session.rollback()
            return jsonify({'error': 'price cannot be negative'}), 400
        if trek.end_date < trek.start_date:
            db.session.rollback()
            return jsonify({'error': 'end_date cannot be before start_date'}), 400

        db.session.commit()
        return jsonify(trek_to_dict(trek))
    except (ValueError, KeyError) as e:
        db.session.rollback()
        return jsonify({'error': f'Invalid data: {e}'}), 400


@api_bp.route('/treks/<int:trek_id>', methods=['DELETE'])
@api_admin_required
def delete_trek(trek_id):
    """DELETE /api/treks/<id> — delete a trek. Admin only.
    Refused if the trek has bookings — booking history must be preserved."""
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    booking_count = Booking.query.filter_by(trek_id=trek.id).count()
    if booking_count:
        return jsonify({'error': f'Cannot delete trek — it has {booking_count} booking(s). '
                                 'Mark it Closed or Completed instead.'}), 400
    db.session.delete(trek)
    db.session.commit()
    return jsonify({'message': f'Trek {trek_id} deleted'})


# ── Bookings Endpoints ────────────────────────────────────────────────────────

@api_bp.route('/bookings', methods=['GET'])
@api_login_required
def list_bookings():
    """GET /api/bookings — admins see all, trekkers see their own, staff see for their treks."""
    if current_user.role == 'admin':
        bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    elif current_user.role == 'staff':
        assigned_trek_ids = [t.id for t in Trek.query.filter_by(assigned_staff_id=current_user.id).all()]
        bookings = Booking.query.filter(Booking.trek_id.in_(assigned_trek_ids)).all()
    else:
        bookings = Booking.query.filter_by(user_id=current_user.id).all()

    return jsonify({
        'count': len(bookings),
        'bookings': [booking_to_dict(b) for b in bookings]
    })


@api_bp.route('/bookings/<int:booking_id>', methods=['GET'])
@api_login_required
def get_booking(booking_id):
    b = Booking.query.get(booking_id)
    if not b:
        return jsonify({'error': 'Booking not found'}), 404
    # Trekkers can only see their own bookings
    if current_user.role == 'trekker' and b.user_id != current_user.id:
        return jsonify({'error': 'Not authorised'}), 403
    return jsonify(booking_to_dict(b))


@api_bp.route('/bookings', methods=['POST'])
@api_login_required
def create_booking():
    """POST /api/bookings — book a trek. Trekker only.
    Body: {"trek_id": 3}
    """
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

    existing = Booking.query.filter_by(
        user_id=current_user.id, trek_id=trek_id
    ).filter(Booking.status != 'Cancelled').first()
    if existing:
        return jsonify({'error': 'You have already booked this trek'}), 400

    booking = Booking(user_id=current_user.id, trek_id=trek_id, status='Booked')
    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()
    return jsonify(booking_to_dict(booking)), 201


@api_bp.route('/bookings/<int:booking_id>', methods=['DELETE'])
@api_login_required
def cancel_booking(booking_id):
    """DELETE /api/bookings/<id> — cancel a booking. Only the owner can cancel."""
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'error': 'Booking not found'}), 404
    if current_user.role == 'trekker' and booking.user_id != current_user.id:
        return jsonify({'error': 'Not authorised'}), 403
    if current_user.role == 'staff':
        return jsonify({'error': 'Staff cannot cancel bookings'}), 403

    if booking.status != 'Booked':
        return jsonify({'error': 'Only active bookings can be cancelled'}), 400

    booking.status = 'Cancelled'
    booking.trek.available_slots += 1
    db.session.commit()
    return jsonify({'message': 'Booking cancelled', 'booking': booking_to_dict(booking)})


# ── Users Endpoints (Admin only) ─────────────────────────────────────────────

@api_bp.route('/users', methods=['GET'])
@api_admin_required
def list_users():
    """GET /api/users?role=trekker|staff — list users. Admin only."""
    role = request.args.get('role')
    query = User.query
    if role:
        query = query.filter_by(role=role)
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({
        'count': len(users),
        'users': [user_to_dict(u) for u in users]
    })


@api_bp.route('/users/<int:user_id>', methods=['GET'])
@api_admin_required
def get_user(user_id):
    u = User.query.get(user_id)
    if not u:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user_to_dict(u))


# ── Stats Endpoint (for dashboards) ──────────────────────────────────────────

@api_bp.route('/stats', methods=['GET'])
@api_login_required
def stats():
    """GET /api/stats — dashboard stats, filtered by role."""
    from sqlalchemy import func

    if current_user.role == 'admin':
        trek_status = dict(db.session.query(Trek.status, func.count(Trek.id)).group_by(Trek.status).all())
        booking_status = dict(db.session.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all())
        difficulty = dict(db.session.query(Trek.difficulty, func.count(Trek.id)).group_by(Trek.difficulty).all())
        return jsonify({
            'total_treks': Trek.query.count(),
            'total_users': User.query.filter_by(role='trekker').count(),
            'total_staff': User.query.filter_by(role='staff').count(),
            'total_bookings': Booking.query.count(),
            'treks_by_status': trek_status,
            'bookings_by_status': booking_status,
            'treks_by_difficulty': difficulty,
        })
    elif current_user.role == 'staff':
        treks = Trek.query.filter_by(assigned_staff_id=current_user.id).all()
        data = []
        for t in treks:
            data.append({
                'trek_id': t.id,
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
