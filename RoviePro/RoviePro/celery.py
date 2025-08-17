import os
from celery import Celery
from RovieGoogleDrive.task import sync_google_drive_folder

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'RoviePro.settings')

app = Celery('RoviePro')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()


