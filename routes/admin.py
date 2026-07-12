from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, Trek, Booking, StaffProfile
from datetime import datetime

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def _parse_trek_form(form):
    """Parse + validate the trek form. Returns (data, error_message)."""
    try:
        data = {
            'duration_days': int(form['duration_days']),
            'total_slots': int(form['total_slots']),
            'price': float(form.get('price', 0) or 0),
            'start_date': datetime.strptime(form['start_date'], '%Y-%m-%d').date(),
            'end_date': datetime.strptime(form['end_date'], '%Y-%m-%d').date(),
        }
    except (ValueError, KeyError):
        return None, 'Invalid input — check that numbers and dates are filled correctly.'
    if data['duration_days'] < 1 or data['total_slots'] < 1:
        return None, 'Duration and total slots must be at least 1.'
    if data['price'] < 0:
        return None, 'Price cannot be negative.'
    if data['end_date'] < data['start_date']:
        return None, 'End date cannot be before start date.'
    return data, None


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role='trekker').count()
    total_staff = User.query.filter_by(role='staff').count()
    total_bookings = Booking.query.count()
    pending_staff = StaffProfile.query.filter_by(approval_status='pending').count()

    # Trek status breakdown
    from sqlalchemy import func
    status_counts = dict(db.session.query(Trek.status, func.count(Trek.id)).group_by(Trek.status).all())
    booking_counts = dict(db.session.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all())
    difficulty_counts = dict(db.session.query(Trek.difficulty, func.count(Trek.id)).group_by(Trek.difficulty).all())

    # Top 5 most-booked treks
    top_treks_rows = db.session.query(
        Trek.trek_name, func.count(Booking.id).label('n')
    ).join(Booking, Booking.trek_id == Trek.id).group_by(Trek.id).order_by(func.count(Booking.id).desc()).limit(5).all()
    top_treks = [[row[0], row[1]] for row in top_treks_rows]  # convert Row → list

    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(5).all()

    return render_template('admin/dashboard.html',
                           recent_bookings=recent_bookings,
                           total_treks=total_treks,
                           total_users=total_users,
                           total_staff=total_staff,
                           total_bookings=total_bookings,
                           pending_staff=pending_staff,
                           status_counts=status_counts,
                           booking_counts=booking_counts,
                           difficulty_counts=difficulty_counts,
                           top_treks=top_treks)


# ── Trek Management ───────────────────────────────────────────────────────────

@admin_bp.route('/treks')
@login_required
@admin_required
def treks():
    query = request.args.get('q', '').strip()
    if query:
        conditions = [Trek.trek_name.ilike(f'%{query}%')]
        if query.isdigit():
            conditions.append(Trek.id == int(query))
        treks = Trek.query.filter(db.or_(*conditions)).order_by(Trek.created_at.desc()).all()
    else:
        treks = Trek.query.order_by(Trek.created_at.desc()).all()

    # Attach live booking count so we can show it in the table
    trek_data = []
    for t in treks:
        booked = Booking.query.filter_by(trek_id=t.id, status='Booked').count()
        trek_data.append({'trek': t, 'booked_count': booked})
    return render_template('admin/treks.html', trek_data=trek_data, query=query)


@admin_bp.route('/treks/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_trek():
    staff_list = User.query.join(StaffProfile).filter(
        User.role == 'staff',
        StaffProfile.approval_status == 'approved'
    ).all()

    if request.method == 'POST':
        data, error = _parse_trek_form(request.form)
        if error:
            flash(error, 'danger')
            return redirect(url_for('admin.new_trek'))

        trek = Trek(
            trek_name=request.form['trek_name'].strip(),
            location=request.form['location'].strip(),
            difficulty=request.form['difficulty'],
            duration_days=data['duration_days'],
            total_slots=data['total_slots'],
            available_slots=data['total_slots'],
            start_date=data['start_date'],
            end_date=data['end_date'],
            description=request.form.get('description', '').strip(),
            price=data['price'],
            assigned_staff_id=request.form.get('assigned_staff_id') or None,
            status='Pending'
        )
        db.session.add(trek)
        db.session.commit()
        flash('Trek created successfully.', 'success')
        return redirect(url_for('admin.treks'))

    return render_template('admin/trek_form.html', trek=None, staff_list=staff_list)


@admin_bp.route('/treks/<int:trek_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    staff_list = User.query.join(StaffProfile).filter(
        User.role == 'staff',
        StaffProfile.approval_status == 'approved'
    ).all()

    if request.method == 'POST':
        data, error = _parse_trek_form(request.form)
        if error:
            flash(error, 'danger')
            return redirect(url_for('admin.edit_trek', trek_id=trek_id))

        trek.trek_name = request.form['trek_name'].strip()
        trek.location = request.form['location'].strip()
        trek.difficulty = request.form['difficulty']
        trek.duration_days = data['duration_days']

        new_total = data['total_slots']
        try:
            new_available = int(request.form['available_slots'])
        except (ValueError, KeyError):
            flash('Invalid available slots value.', 'danger')
            return redirect(url_for('admin.edit_trek', trek_id=trek_id))
        active_bookings = Booking.query.filter_by(trek_id=trek.id, status='Booked').count()

        # Consistency check: total must be >= active bookings, available must equal total - active
        if new_total < active_bookings:
            flash(f'Cannot set total slots to {new_total} — there are already {active_bookings} active bookings.', 'danger')
            return redirect(url_for('admin.edit_trek', trek_id=trek_id))
        if new_available != (new_total - active_bookings):
            flash(f'Available slots auto-corrected to {new_total - active_bookings} (total - {active_bookings} bookings).', 'info')
            new_available = new_total - active_bookings

        trek.total_slots = new_total
        trek.available_slots = new_available
        trek.start_date = data['start_date']
        trek.end_date = data['end_date']
        trek.description = request.form.get('description', '').strip()
        trek.price = data['price']
        trek.assigned_staff_id = request.form.get('assigned_staff_id') or None
        trek.status = request.form['status']
        db.session.commit()
        flash('Trek updated.', 'success')
        return redirect(url_for('admin.treks'))

    return render_template('admin/trek_form.html', trek=trek, staff_list=staff_list)


@admin_bp.route('/treks/<int:trek_id>/status', methods=['POST'])
@login_required
@admin_required
def change_trek_status(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    new_status = request.form.get('status')
    if new_status in ('Pending', 'Approved', 'Open', 'Ongoing', 'Closed', 'Completed'):
        trek.status = new_status
        if new_status == 'Completed':
            Booking.query.filter_by(trek_id=trek.id, status='Booked').update({'status': 'Completed'})
        db.session.commit()
        flash(f'Trek status changed to {new_status}.', 'success')
    return redirect(url_for('admin.treks'))


@admin_bp.route('/treks/<int:trek_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    # Treks with bookings can't be deleted — booking history must be preserved.
    booking_count = Booking.query.filter_by(trek_id=trek.id).count()
    if booking_count:
        flash(f'Cannot delete "{trek.trek_name}" — it has {booking_count} booking(s). '
              'Mark it Closed or Completed instead.', 'danger')
        return redirect(url_for('admin.treks'))
    db.session.delete(trek)
    db.session.commit()
    flash('Trek deleted.', 'info')
    return redirect(url_for('admin.treks'))


# ── Staff Management ──────────────────────────────────────────────────────────

@admin_bp.route('/staff')
@login_required
@admin_required
def staff():
    query = request.args.get('q', '').strip()
    staff_query = User.query.filter_by(role='staff')
    if query:
        conditions = [User.name.ilike(f'%{query}%')]
        if query.isdigit():
            conditions.append(User.id == int(query))
        staff_query = staff_query.filter(db.or_(*conditions))
    staff_list = staff_query.order_by(User.created_at.desc()).all()
    return render_template('admin/staff.html', staff_list=staff_list, query=query)


@admin_bp.route('/staff/<int:user_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_staff(user_id):
    profile = StaffProfile.query.filter_by(user_id=user_id).first_or_404()
    profile.approval_status = 'approved'
    User.query.get(user_id).status = 'active'
    db.session.commit()
    flash('Staff approved.', 'success')
    return redirect(url_for('admin.staff'))


@admin_bp.route('/staff/<int:user_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_staff(user_id):
    profile = StaffProfile.query.filter_by(user_id=user_id).first_or_404()
    profile.approval_status = 'rejected'
    db.session.commit()
    flash('Staff rejected.', 'info')
    return redirect(url_for('admin.staff'))


@admin_bp.route('/staff/<int:user_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_staff(user_id):
    user = User.query.get_or_404(user_id)
    user.status = 'blacklisted'
    profile = StaffProfile.query.filter_by(user_id=user_id).first()
    if profile:
        profile.approval_status = 'blacklisted'
    db.session.commit()
    flash(f'{user.name} has been blacklisted.', 'warning')
    return redirect(url_for('admin.staff'))


# ── User Management ───────────────────────────────────────────────────────────

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    query = request.args.get('q', '').strip()
    user_query = User.query.filter_by(role='trekker')
    if query:
        conditions = [User.name.ilike(f'%{query}%')]
        if query.isdigit():
            conditions.append(User.id == int(query))
        user_query = user_query.filter(db.or_(*conditions))
    user_list = user_query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', user_list=user_list, query=query)


@admin_bp.route('/users/<int:user_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_user(user_id):
    user = User.query.get_or_404(user_id)
    user.status = 'blacklisted'
    db.session.commit()
    flash(f'{user.name} has been blacklisted.', 'warning')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/<int:user_id>/activate', methods=['POST'])
@login_required
@admin_required
def activate_user(user_id):
    user = User.query.get_or_404(user_id)
    user.status = 'active'
    db.session.commit()
    flash(f'{user.name} reactivated.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/<int:user_id>')
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    bookings = Booking.query.filter_by(user_id=user_id).order_by(Booking.booking_date.desc()).all()
    return render_template('admin/user_detail.html', user=user, bookings=bookings)


# ── Bookings ──────────────────────────────────────────────────────────────────

@admin_bp.route('/bookings')
@login_required
@admin_required
def bookings():
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    return render_template('admin/bookings.html', bookings=bookings, trek=None)


@admin_bp.route('/treks/<int:trek_id>/bookings')
@login_required
@admin_required
def trek_bookings(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    bookings = Booking.query.filter_by(trek_id=trek_id).order_by(Booking.booking_date.desc()).all()
    return render_template('admin/bookings.html', bookings=bookings, trek=trek)
