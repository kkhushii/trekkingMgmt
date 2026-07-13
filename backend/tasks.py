"""Celery batch jobs (run on Redis).

- send_booking_reminders : scheduled daily by Celery beat.
- export_bookings_csv    : triggered on demand from POST /api/jobs/export.

Each task pushes a Flask app context so it can use the SQLAlchemy models.
"""
import os
import csv
from datetime import date, timedelta

from celery_app import celery

EXPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exports')


def _app_context():
    from app import app
    return app.app_context()


@celery.task(name='tasks.send_booking_reminders')
def send_booking_reminders():
    """Remind every trekker with an active booking on a trek starting within 3 days."""
    with _app_context():
        from models import Trek, Booking
        window = date.today() + timedelta(days=3)
        treks = Trek.query.filter(
            Trek.status == 'Open',
            Trek.start_date >= date.today(),
            Trek.start_date <= window,
        ).all()
        sent = 0
        for t in treks:
            for b in Booking.query.filter_by(trek_id=t.id, status='Booked').all():
                # No mail server configured; a real deployment would send an email here.
                print(f"[REMINDER] {b.user.email} -> '{t.trek_name}' starts {t.start_date}")
                sent += 1
        return {'reminders_sent': sent}


@celery.task(name='tasks.export_bookings_csv')
def export_bookings_csv(user_id):
    """Export the bookings visible to a user as a CSV file, return its filename."""
    with _app_context():
        from models import User, Trek, Booking
        user = User.query.get(user_id)
        if user is None:
            return {'error': 'user not found'}

        if user.role == 'admin':
            bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
        elif user.role == 'staff':
            ids = [t.id for t in Trek.query.filter_by(assigned_staff_id=user_id).all()]
            bookings = Booking.query.filter(Booking.trek_id.in_(ids)).all()
        else:
            bookings = Booking.query.filter_by(user_id=user_id).all()

        os.makedirs(EXPORT_DIR, exist_ok=True)
        filename = f'bookings_user{user_id}.csv'
        with open(os.path.join(EXPORT_DIR, filename), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Booking ID', 'Trek', 'Trekker', 'Booking Date', 'Status', 'Payment'])
            for b in bookings:
                w.writerow([
                    b.id,
                    b.trek.trek_name if b.trek else '',
                    b.user.name if b.user else '',
                    b.booking_date.isoformat() if b.booking_date else '',
                    b.status,
                    b.payment_status,
                ])
        return {'file': filename, 'rows': len(bookings)}
