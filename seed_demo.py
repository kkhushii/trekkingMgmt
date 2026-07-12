"""
Populate the database with realistic demo data for the viva / demo.

Usage:
    python seed_demo.py          # creates admin (if missing) + demo dataset
    python seed_demo.py --reset  # wipes everything first, then reseeds

Idempotent: without --reset it only adds demo data when no treks exist yet,
so running it twice won't create duplicates.

Creates:
  - 1 admin (admin@trek.com / admin123)
  - 4 staff  (3 approved, 1 pending) — password: staff123
  - 6 trekkers (1 blacklisted)       — password: trek123
  - 9 treks across every status / difficulty, dated relative to today
  - ~20 bookings (Booked / Completed / Cancelled, mixed payment status)
Slot counts are computed so available_slots == total_slots - active bookings.
"""
import sys
from datetime import date, timedelta

from app import create_app
from models import db, User, Trek, Booking, StaffProfile
from werkzeug.security import generate_password_hash

TODAY = date.today()


def pw(raw):
    return generate_password_hash(raw, method='pbkdf2:sha256')


def get_or_create_admin():
    admin = User.query.filter_by(email='admin@trek.com').first()
    if not admin:
        admin = User(name='Admin', email='admin@trek.com',
                     password_hash=pw('admin123'), role='admin', status='active')
        db.session.add(admin)
    return admin


def seed():
    # ── Staff (with profiles) ────────────────────────────────────────────────
    staff_specs = [
        ('Tenzing Sherpa',  'tenzing@trek.com', 12, 'AMGA, Wilderness First Responder', 'Himalayan expedition lead.', 'approved', 'active'),
        ('Aarti Rawat',     'aarti@trek.com',    7, 'Basic Mountaineering Course (NIM)', 'Loves Garhwal high-altitude routes.', 'approved', 'active'),
        ('Marcus Vogel',    'marcus@trek.com',   9, 'IFMGA Aspirant, First Aid',         'Alpine and glacier specialist.', 'approved', 'active'),
        ('Ravi Nair',       'ravi@trek.com',     3, 'First Aid',                          'New guide awaiting clearance.', 'pending', 'active'),
    ]
    staff = {}
    for name, email, exp, cert, bio, appr, status in staff_specs:
        u = User(name=name, email=email, password_hash=pw('staff123'),
                 role='staff', phone='90000%05d' % (abs(hash(email)) % 100000), status=status)
        db.session.add(u)
        db.session.flush()
        db.session.add(StaffProfile(user_id=u.id, experience_years=exp,
                                    certifications=cert, bio=bio, approval_status=appr))
        staff[name] = u

    # ── Trekkers ─────────────────────────────────────────────────────────────
    trekker_specs = [
        ('Priya Menon',    'priya@example.com',   'active'),
        ('Rahul Verma',    'rahul@example.com',   'active'),
        ('Sneha Kulkarni', 'sneha@example.com',   'active'),
        ('Daniel Cho',     'daniel@example.com',  'active'),
        ('Fatima Sheikh',  'fatima@example.com',  'active'),
        ('Vikram Singh',   'vikram@example.com',  'blacklisted'),
    ]
    trekkers = {}
    for name, email, status in trekker_specs:
        u = User(name=name, email=email, password_hash=pw('trek123'),
                 role='trekker', phone='80000%05d' % (abs(hash(email)) % 100000), status=status)
        db.session.add(u)
        trekkers[name] = u
    db.session.flush()

    def d(offset):
        return TODAY + timedelta(days=offset)

    # ── Treks ────────────────────────────────────────────────────────────────
    # (name, location, difficulty, days, slots, staff, status, start_off, price, desc)
    trek_specs = [
        ('Kedarkantha Winter Trek', 'Uttarakhand, India', 'Moderate', 6, 20, 'Aarti Rawat',   'Open',      18,  8500,  'Snow-laden summit with pine forests and clear ridge views.'),
        ('Hampta Pass Crossing',    'Himachal, India',    'Moderate', 5, 16, 'Aarti Rawat',   'Open',      30,  9500,  'Dramatic crossover from lush Kullu to arid Spiti.'),
        ('Valley of Flowers',       'Uttarakhand, India', 'Easy',     4, 24, 'Tenzing Sherpa','Open',      45,  7000,  'UNESCO alpine meadow bursting with wildflowers.'),
        ('Roopkund Mystery Lake',   'Uttarakhand, India', 'Hard',     8, 12, 'Tenzing Sherpa','Approved',  60, 13500,  'High-altitude glacial lake with ancient skeletons.'),
        ('Brahmatal Ridge',         'Uttarakhand, India', 'Easy',     5, 18, 'Aarti Rawat',   'Open',      25,  8000,  'Frozen lake and Trishul–Nanda Ghunti panoramas.'),
        ('Chadar Frozen River',     'Ladakh, India',      'Hard',     9, 10, 'Marcus Vogel',  'Pending',   90, 22000,  'Walk the frozen Zanskar — a bucket-list winter trek.'),
        ('Triund Day Hike',         'Himachal, India',    'Easy',     2, 30, 'Marcus Vogel',  'Completed', -20, 2500,  'Quick, rewarding ridge hike above McLeod Ganj.'),
        ('Sandakphu Sunrise',       'West Bengal, India', 'Moderate', 6, 20, 'Tenzing Sherpa','Completed', -35, 11000, 'Sleeping-Buddha view of four 8000ers at dawn.'),
        ('Stok Kangri Attempt',     'Ladakh, India',      'Hard',     10, 8, 'Marcus Vogel',  'Closed',    120, 32000, 'Demanding 6000m summit push (permit-dependent).'),
    ]
    treks = {}
    for name, loc, diff, days, slots, staff_name, status, start_off, price, desc in trek_specs:
        t = Trek(trek_name=name, location=loc, difficulty=diff, duration_days=days,
                 total_slots=slots, available_slots=slots,
                 assigned_staff_id=staff[staff_name].id, status=status,
                 start_date=d(start_off), end_date=d(start_off + days - 1),
                 description=desc, price=price)
        db.session.add(t)
        treks[name] = t
    db.session.flush()

    # ── Bookings ─────────────────────────────────────────────────────────────
    # (trekker, trek, status, payment)
    booking_specs = [
        ('Priya Menon',    'Kedarkantha Winter Trek', 'Booked',    'Paid'),
        ('Rahul Verma',    'Kedarkantha Winter Trek', 'Booked',    'Paid'),
        ('Sneha Kulkarni', 'Kedarkantha Winter Trek', 'Booked',    'Pending'),
        ('Daniel Cho',     'Hampta Pass Crossing',    'Booked',    'Paid'),
        ('Fatima Sheikh',  'Hampta Pass Crossing',    'Booked',    'Pending'),
        ('Priya Menon',    'Valley of Flowers',       'Booked',    'Paid'),
        ('Rahul Verma',    'Valley of Flowers',       'Cancelled', 'Pending'),
        ('Sneha Kulkarni', 'Brahmatal Ridge',         'Booked',    'Paid'),
        ('Daniel Cho',     'Brahmatal Ridge',         'Booked',    'Paid'),
        ('Fatima Sheikh',  'Brahmatal Ridge',         'Booked',    'Pending'),
        # Past treks → Completed bookings
        ('Priya Menon',    'Triund Day Hike',         'Completed', 'Paid'),
        ('Rahul Verma',    'Triund Day Hike',         'Completed', 'Paid'),
        ('Sneha Kulkarni', 'Triund Day Hike',         'Completed', 'Paid'),
        ('Daniel Cho',     'Triund Day Hike',         'Cancelled', 'Pending'),
        ('Fatima Sheikh',  'Sandakphu Sunrise',       'Completed', 'Paid'),
        ('Priya Menon',    'Sandakphu Sunrise',       'Completed', 'Paid'),
        ('Rahul Verma',    'Sandakphu Sunrise',       'Completed', 'Pending'),
        ('Daniel Cho',     'Sandakphu Sunrise',       'Completed', 'Paid'),
    ]
    active_counts = {}
    for trekker_name, trek_name, status, payment in booking_specs:
        t = treks[trek_name]
        db.session.add(Booking(user_id=trekkers[trekker_name].id, trek_id=t.id,
                               status=status, payment_status=payment))
        if status == 'Booked':
            active_counts[trek_name] = active_counts.get(trek_name, 0) + 1

    # Keep available_slots consistent with active (Booked) bookings
    for name, t in treks.items():
        t.available_slots = t.total_slots - active_counts.get(name, 0)

    db.session.commit()
    print(f"Seeded {len(staff)} staff, {len(trekkers)} trekkers, "
          f"{len(treks)} treks, {len(booking_specs)} bookings.")


def main():
    reset = '--reset' in sys.argv
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
            print("Dropped all tables.")
        db.create_all()
        get_or_create_admin()
        db.session.commit()

        if Trek.query.count() > 0:
            print("Treks already exist — skipping demo seed. Use --reset to rebuild.")
            return
        seed()
        print("Demo database ready.")
        print("  admin@trek.com / admin123   (admin)")
        print("  aarti@trek.com / staff123   (approved staff)")
        print("  ravi@trek.com  / staff123   (pending staff)")
        print("  priya@example.com / trek123 (trekker)")


if __name__ == '__main__':
    main()
