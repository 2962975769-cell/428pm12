import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ordering_system.settings')

app = Celery('ordering_system')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_schedule = {
    'check-inventory-alert-every-hour': {
        'task': 'restaurant.tasks.check_inventory_alerts',
        'schedule': crontab(minute=0),
    },
    'update-member-levels-daily': {
        'task': 'user.tasks.update_member_levels',
        'schedule': crontab(hour=0, minute=0),
    },
    'clean-expired-coupons-daily': {
        'task': 'marketing.tasks.clean_expired_coupons',
        'schedule': crontab(hour=1, minute=0),
    },
}
