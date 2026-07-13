from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from models import db, Trek, Booking, User, StaffProfile
from werkzeug.security import generate_password_hash

staff_bp = Blueprint('staff', __name__)


def staff_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'staff':
            flash('Staff access required.', 'danger')
            return redirect(url_for('auth.login'))
        profile = StaffProfile.query.filter_by(user_id=current_user.id).first()
        if not profile or profile.approval_status != 'approved':
            flash('Your account is pending admin approval.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@staff_bp.route('/dashboard')
@login_required
@staff_required
def dashboard():
    treks = Trek.query.filter_by(assigned_staff_id=current_user.id).all()
    trek_data = []
    for trek in treks:
        count = Booking.query.filter_by(trek_id=trek.id, status='Booked').count()
        trek_data.append({'trek': trek, 'booked_count': count})
    return render_template('staff/dashboard.html', trek_data=trek_data)


@staff_bp.route('/trek/<int:trek_id>')
@login_required
@staff_required
def trek_detail(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if trek.assigned_staff_id != current_user.id:
        flash('You are not assigned to this trek.', 'danger')
        return redirect(url_for('staff.dashboard'))
    bookings = Booking.query.filter_by(trek_id=trek_id).all()
    return render_template('staff/trek_detail.html', trek=trek, bookings=bookings)


@staff_bp.route('/trek/<int:trek_id>/update', methods=['POST'])
@login_required
@staff_required
def update_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if trek.assigned_staff_id != current_user.id:
        flash('Not authorised.', 'danger')
        return redirect(url_for('staff.dashboard'))

    new_slots = request.form.get('available_slots')
    new_status = request.form.get('status')
    active_bookings = Booking.query.filter_by(trek_id=trek.id, status='Booked').count()

    if new_slots is not None:
        slots = int(new_slots)
        if slots < 0:
            flash('Slots cannot be negative.', 'danger')
            return redirect(url_for('staff.trek_detail', trek_id=trek_id))
        # Available slots must not exceed total_slots - actual bookings
        max_allowed = trek.total_slots - active_bookings
        if slots > max_allowed:
            flash(f'Cannot set available slots to {slots} — {active_bookings} bookings exist. Max: {max_allowed}.', 'danger')
            return redirect(url_for('staff.trek_detail', trek_id=trek_id))
        trek.available_slots = slots

    if new_status in ('Open', 'Ongoing', 'Closed', 'Completed'):
        trek.status = new_status
        # When trek is completed, mark all active bookings as Completed too
        if new_status == 'Completed':
            Booking.query.filter_by(trek_id=trek.id, status='Booked').update({'status': 'Completed'})

    db.session.commit()
    flash('Trek updated.', 'success')
    return redirect(url_for('staff.trek_detail', trek_id=trek_id))


@staff_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@staff_required
def profile():
    profile = StaffProfile.query.filter_by(user_id=current_user.id).first()
    if request.method == 'POST':
        current_user.name = request.form.get('name', current_user.name).strip()
        current_user.phone = request.form.get('phone', current_user.phone).strip()
        profile.experience_years = int(request.form.get('experience_years', 0))
        profile.certifications = request.form.get('certifications', '').strip()
        profile.bio = request.form.get('bio', '').strip()
        new_password = request.form.get('new_password', '')
        if new_password:
            current_user.password_hash = generate_password_hash(new_password, method='pbkdf2:sha256')
        db.session.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('staff.profile'))
    return render_template('staff/profile.html', profile=profile)
