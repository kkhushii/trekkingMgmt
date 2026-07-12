"""
Run this once to create the database tables and seed the admin user.
Usage: python seed.py

Also runs a consistency check: makes sure every trek's `available_slots`
matches (total_slots - active bookings). If any trek has drifted, it's fixed.
"""
from app import create_app
from models import db, User, Trek, Booking
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():
    db.create_all()

    # Seed admin only if not already present
    if not User.query.filter_by(email='admin@trek.com').first():
        admin = User(
            name='Admin',
            email='admin@trek.com',
            password_hash=generate_password_hash('admin123', method='pbkdf2:sha256'),
            role='admin',
            status='active'
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin seeded: admin@trek.com / admin123")
    else:
        print("Admin already exists.")

    # Reconcile trek slot counts against actual bookings
    fixed = 0
    for t in Trek.query.all():
        active = Booking.query.filter_by(trek_id=t.id, status='Booked').count()
        correct = t.total_slots - active
        if t.available_slots != correct:
            print(f"Reconciled '{t.trek_name}': {t.available_slots} → {correct}")
            t.available_slots = correct
            fixed += 1
    if fixed:
        db.session.commit()
        print(f"Reconciled {fixed} trek(s).")

    print("Database ready.")
