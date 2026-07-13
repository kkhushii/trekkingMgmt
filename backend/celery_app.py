"""Celery application — Redis broker + result backend.

Run a worker with:      celery -A celery_app.celery worker --loglevel=info
Run the scheduler with: celery -A celery_app.celery beat --loglevel=info
"""
import os
from celery import Celery
from celery.schedules import crontab

REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')

celery = Celery(
    'trekking',
    broker=os.environ.get('CELERY_BROKER_URL', REDIS_URL),
    backend=os.environ.get('CELERY_RESULT_BACKEND', REDIS_URL),
    include=['tasks'],
)

celery.conf.timezone = 'UTC'
celery.conf.beat_schedule = {
    # Batch job: every morning, remind trekkers whose trek starts soon.
    'daily-booking-reminders': {
        'task': 'tasks.send_booking_reminders',
        'schedule': crontab(hour=8, minute=0),
    },
}
