"""Create the database tables and seed demo data.

Usage: python seed.py

Seeds an admin, one approved staff, one pending staff, one trekker, and a handful
of treks. Idempotent — safe to run more than once. Also reconciles every trek's
available_slots against its actual active bookings.
"""
from datetime import date

from app import app
from models import db, User, Trek, Booking, StaffProfile
from werkzeug.security import generate_password_hash


def get_or_create_user(name, email, password, role, status='active'):
    user = User.query.filter_by(email=email).first()
    if user:
        return user, False
    user = User(name=name, email=email, password_hash=generate_password_hash(password),
                role=role, status=status)
    db.session.add(user)
    db.session.flush()
    return user, True


with app.app_context():
    db.create_all()

    get_or_create_user('Admin', 'admin@trek.com', 'admin123', 'admin')

    staff1, new_staff = get_or_create_user('Tenzing Sherpa', 'staff1@trek.com', 'staff123', 'staff')
    if new_staff:
        db.session.add(StaffProfile(user_id=staff1.id, approval_status='approved',
                                    experience_years=8, bio='Lead guide, Himalayan treks.'))

    pending, new_pending = get_or_create_user('Pending Guide', 'newstaff@trek.com', 'staff123', 'staff', status='pending')
    if new_pending:
        db.session.add(StaffProfile(user_id=pending.id, approval_status='pending', experience_years=2))

    get_or_create_user('Riya Trekker', 'trekker1@test.com', 'trek123', 'trekker')
    db.session.commit()

    if Trek.query.count() == 0:
        seed_treks = [
            ('Valley of Flowers', 'Uttarakhand', 'Easy', 4, 20, 'Open', staff1.id, 3500),
            ('Hampta Pass', 'Himachal Pradesh', 'Moderate', 5, 15, 'Open', staff1.id, 8000),
            ('Kedarkantha', 'Uttarakhand', 'Easy', 6, 25, 'Open', None, 9500),
            ('Stok Kangri', 'Ladakh', 'Hard', 8, 12, 'Approved', staff1.id, 22000),
            ('Pin Bhaba Pass', 'Himachal Pradesh', 'Hard', 9, 10, 'Closed', staff1.id, 18000),
        ]
        for name, loc, diff, days, slots, status, staff_id, price in seed_treks:
            db.session.add(Trek(
                trek_name=name, location=loc, difficulty=diff, duration_days=days,
                total_slots=slots, available_slots=slots, status=status,
                assigned_staff_id=staff_id, price=price,
                start_date=date(2026, 9, 1), end_date=date(2026, 9, 1 + min(days, 9)),
                description=f'{diff} {days}-day trek in {loc}.',
            ))
        db.session.commit()
        print(f"Seeded {len(seed_treks)} treks.")

    # Reconcile slot counts against actual bookings
    fixed = 0
    for t in Trek.query.all():
        active = Booking.query.filter_by(trek_id=t.id, status='Booked').count()
        if t.available_slots != t.total_slots - active:
            t.available_slots = t.total_slots - active
            fixed += 1
    if fixed:
        db.session.commit()
        print(f"Reconciled {fixed} trek(s).")

    print("Database ready.")
    print("  admin@trek.com / admin123   |   staff1@trek.com / staff123   |   trekker1@test.com / trek123")
