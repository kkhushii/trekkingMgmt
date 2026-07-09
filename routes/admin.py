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


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role='trekker').count()
    total_staff = User.query.filter_by(role='staff').count()
    total_bookings = Booking.query.count()
    pending_staff = StaffProfile.query.filter_by(approval_status='pending').count()
    return render_template('admin/dashboard.html',
                           total_treks=total_treks,
                           total_users=total_users,
                           total_staff=total_staff,
                           total_bookings=total_bookings,
                           pending_staff=pending_staff)


# ── Trek Management ───────────────────────────────────────────────────────────

@admin_bp.route('/treks')
@login_required
@admin_required
def treks():
    query = request.args.get('q', '').strip()
    if query:
        treks = Trek.query.filter(
            Trek.trek_name.ilike(f'%{query}%') | (Trek.id == query if query.isdigit() else False)
        ).all()
    else:
        treks = Trek.query.order_by(Trek.created_at.desc()).all()
    return render_template('admin/treks.html', treks=treks, query=query)


@admin_bp.route('/treks/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_trek():
    staff_list = User.query.join(StaffProfile).filter(
        User.role == 'staff',
        StaffProfile.approval_status == 'approved'
    ).all()

    if request.method == 'POST':
        trek = Trek(
            trek_name=request.form['trek_name'].strip(),
            location=request.form['location'].strip(),
            difficulty=request.form['difficulty'],
            duration_days=int(request.form['duration_days']),
            total_slots=int(request.form['total_slots']),
            available_slots=int(request.form['total_slots']),
            start_date=datetime.strptime(request.form['start_date'], '%Y-%m-%d').date(),
            end_date=datetime.strptime(request.form['end_date'], '%Y-%m-%d').date(),
            description=request.form.get('description', '').strip(),
            price=float(request.form.get('price', 0)),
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
        trek.trek_name = request.form['trek_name'].strip()
        trek.location = request.form['location'].strip()
        trek.difficulty = request.form['difficulty']
        trek.duration_days = int(request.form['duration_days'])
        trek.total_slots = int(request.form['total_slots'])
        trek.available_slots = int(request.form['available_slots'])
        trek.start_date = datetime.strptime(request.form['start_date'], '%Y-%m-%d').date()
        trek.end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()
        trek.description = request.form.get('description', '').strip()
        trek.price = float(request.form.get('price', 0))
        trek.assigned_staff_id = request.form.get('assigned_staff_id') or None
        trek.status = request.form['status']
        db.session.commit()
        flash('Trek updated.', 'success')
        return redirect(url_for('admin.treks'))

    return render_template('admin/trek_form.html', trek=trek, staff_list=staff_list)


@admin_bp.route('/treks/<int:trek_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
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
        staff_query = staff_query.filter(
            User.name.ilike(f'%{query}%') | (User.id == int(query) if query.isdigit() else False)
        )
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
        user_query = user_query.filter(
            User.name.ilike(f'%{query}%') | (User.id == int(query) if query.isdigit() else False)
        )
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


# ── Bookings ──────────────────────────────────────────────────────────────────

@admin_bp.route('/bookings')
@login_required
@admin_required
def bookings():
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    return render_template('admin/bookings.html', bookings=bookings)
