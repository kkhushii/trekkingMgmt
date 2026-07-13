from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, StaffProfile

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)
    # Logged-out visitors get the landing page with role selection
    return render_template('auth/landing.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password_hash, password):
            flash('Invalid email or password.', 'danger')
            return render_template('auth/login.html')

        if user.status == 'blacklisted':
            flash('Your account has been blacklisted. Contact admin.', 'danger')
            return render_template('auth/login.html')

        # Staff: check approval
        if user.role == 'staff':
            profile = StaffProfile.query.filter_by(user_id=user.id).first()
            if not profile or profile.approval_status != 'approved':
                flash('Your staff account is pending admin approval.', 'warning')
                return render_template('auth/login.html')

        # "Remember me" keeps the session across browser restarts
        remember = request.form.get('remember') == 'on'
        login_user(user, remember=remember)
        flash(f'Welcome back, {user.name}!', 'success')
        return _redirect_by_role(user)

    return render_template('auth/login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        role = request.form.get('role', 'trekker')  # trekker or staff
        phone = request.form.get('phone', '').strip()

        # Only trekker/staff can self-register (admin is pre-seeded)
        if role not in ('trekker', 'staff'):
            flash('Invalid registration.', 'danger')
            return render_template('auth/register.html')

        # Backend validation (HTML5 validation can be bypassed)
        if not name or not email or not password:
            flash('Name, email and password are required.', 'danger')
            return render_template('auth/register.html')
        if '@' not in email or '.' not in email.split('@')[-1]:
            flash('Please enter a valid email address.', 'danger')
            return render_template('auth/register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('auth/register.html')
        if password != request.form.get('confirm_password', ''):
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('auth/register.html')

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password, method='pbkdf2:sha256'),
            role=role,
            phone=phone,
            status='active'
        )
        db.session.add(user)
        db.session.flush()  # get user.id before commit

        if role == 'staff':
            profile = StaffProfile(user_id=user.id, approval_status='pending')
            db.session.add(profile)

        db.session.commit()

        if role == 'staff':
            flash('Registration successful! Await admin approval before logging in.', 'info')
        else:
            flash('Registration successful! You can now log in.', 'success')

        return redirect(url_for('auth.login'))

    return render_template('auth/register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('auth.login'))


def _redirect_by_role(user):
    if user.role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif user.role == 'staff':
        return redirect(url_for('staff.dashboard'))
    else:
        return redirect(url_for('user.dashboard'))
