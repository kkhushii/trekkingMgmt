"""
Run this once to create the database tables and seed the admin user.
Usage: python seed.py
"""
from app import create_app
from models import db, User
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():
    db.create_all()

    # Seed admin only if not already present
    if not User.query.filter_by(email='admin@trek.com').first():
        admin = User(
            name='Admin',
            email='admin@trek.com',
            password_hash=generate_password_hash('admin123'),
            role='admin',
            status='active'
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin seeded: admin@trek.com / admin123")
    else:
        print("Admin already exists.")

    print("Database ready.")
