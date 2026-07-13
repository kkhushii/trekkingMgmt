from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from datetime import date
from models import db, Trek, Booking, User
from werkzeug.security import generate_password_hash

user_bp = Blueprint('user', __name__)


def trekker_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'trekker':
            flash('Access denied.', 'danger')
            return redirect(url_for('auth.login'))
        if current_user.status == 'blacklisted':
            flash('Your account has been blacklisted.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@user_bp.route('/dashboard')
@login_required
@trekker_required
def dashboard():
    open_treks = Trek.query.filter_by(status='Open').order_by(Trek.start_date).limit(6).all()
    my_bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.booking_date.desc()).all()

    # Stats for user chart
    stats = {
        'Booked':    sum(1 for b in my_bookings if b.status == 'Booked'),
        'Completed': sum(1 for b in my_bookings if b.status == 'Completed'),
        'Cancelled': sum(1 for b in my_bookings if b.status == 'Cancelled'),
    }

    return render_template('user/dashboard.html', open_treks=open_treks,
                           my_bookings=my_bookings, stats=stats, today=date.today())


@user_bp.route('/treks')
@login_required
@trekker_required
def treks():
    query = request.args.get('q', '').strip()
    difficulty = request.args.get('difficulty', '').strip()
    location = request.args.get('location', '').strip()

    trek_query = Trek.query.filter_by(status='Open')

    if query:
        trek_query = trek_query.filter(Trek.trek_name.ilike(f'%{query}%'))
    if difficulty:
        trek_query = trek_query.filter_by(difficulty=difficulty)
    if location:
        trek_query = trek_query.filter(Trek.location.ilike(f'%{location}%'))

    treks = trek_query.order_by(Trek.start_date).all()
    return render_template('user/treks.html', treks=treks, query=query,
                           difficulty=difficulty, location=location)


@user_bp.route('/treks/<int:trek_id>')
@login_required
@trekker_required
def trek_detail(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    # Check if user already has an active booking
    already_booked = Booking.query.filter_by(
        user_id=current_user.id, trek_id=trek_id
    ).filter(Booking.status != 'Cancelled').first() is not None
    return render_template('user/trek_detail.html', trek=trek, already_booked=already_booked)


@user_bp.route('/treks/<int:trek_id>/book', methods=['POST'])
@login_required
@trekker_required
def book_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)

    if trek.status != 'Open':
        flash('This trek is not open for booking.', 'danger')
        return redirect(url_for('user.treks'))

    if trek.available_slots <= 0:
        flash('No available slots for this trek.', 'danger')
        return redirect(url_for('user.treks'))

    # Prevent duplicate booking
    existing = Booking.query.filter_by(
        user_id=current_user.id,
        trek_id=trek_id
    ).filter(Booking.status != 'Cancelled').first()

    if existing:
        flash('You have already booked this trek.', 'warning')
        return redirect(url_for('user.treks'))

    booking = Booking(user_id=current_user.id, trek_id=trek_id, status='Booked')
    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()
    flash(f'Successfully booked "{trek.trek_name}"!', 'success')
    return redirect(url_for('user.my_bookings'))


@user_bp.route('/bookings')
@login_required
@trekker_required
def my_bookings():
    bookings = Booking.query.filter_by(user_id=current_user.id)\
                            .order_by(Booking.booking_date.desc()).all()
    return render_template('user/bookings.html', bookings=bookings)


@user_bp.route('/bookings/<int:booking_id>/cancel', methods=['POST'])
@login_required
@trekker_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.user_id != current_user.id:
        flash('Not authorised.', 'danger')
        return redirect(url_for('user.my_bookings'))
    if booking.status != 'Booked':
        flash('Only active bookings can be cancelled.', 'warning')
        return redirect(url_for('user.my_bookings'))

    booking.status = 'Cancelled'
    booking.trek.available_slots += 1
    db.session.commit()
    flash('Booking cancelled.', 'info')
    return redirect(url_for('user.my_bookings'))


@user_bp.route('/history')
@login_required
@trekker_required
def history():
    completed = Booking.query.filter_by(
        user_id=current_user.id, status='Completed'
    ).order_by(Booking.booking_date.desc()).all()
    return render_template('user/history.html', bookings=completed)


@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@trekker_required
def profile():
    if request.method == 'POST':
        current_user.name = request.form.get('name', current_user.name).strip()
        current_user.phone = request.form.get('phone', current_user.phone).strip()
        new_password = request.form.get('new_password', '')
        if new_password:
            current_user.password_hash = generate_password_hash(new_password, method='pbkdf2:sha256')
        db.session.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('user.profile'))
    return render_template('user/profile.html')
