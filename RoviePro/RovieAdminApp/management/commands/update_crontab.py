import os
import json
from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule, PeriodicTask


class Command(BaseCommand):
    help = "Update the crontab schedule for a periodic task"

    def handle(self, *args, **kwargs):
        try:
            # Get environment variables
            hour = os.environ.get("CRON_HOUR", "4")
            minute = os.environ.get("CRON_MINUTE", "0")
            timezone = os.environ.get("TIME_ZONE", "America/New_York")

            # Task arguments
            task_args = ["GENERAL (general access)", "local_general_access_folder"]
            json_args = json.dumps(task_args)

            # Create or update the crontab schedule
            schedule, created = CrontabSchedule.objects.get_or_create(
                minute=minute,
                hour=hour,
                day_of_week="*",  # Runs every day
                day_of_month="*",
                month_of_year="*",
                timezone=timezone,
            )

            # Create or update the periodic task
            task, created = PeriodicTask.objects.get_or_create(
                name="My Scheduled Task",
                crontab=schedule,
                defaults={
                    "task": "RovieGoogleDrive.task.sync_google_drive_folder",  # Change to your actual task
                    "args": json_args,
                },
            )

            self.stdout.write(self.style.SUCCESS(f"Crontab Updated: Runs at {hour}:{minute} {timezone}"))
        except Exception as e:
            self.stderr.write(f"Error updating crontab: {e}")
