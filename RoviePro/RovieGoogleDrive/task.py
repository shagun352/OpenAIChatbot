from celery import shared_task
from RovieGoogleDrive.google_drive_api import GoogleDriveAPI
import os
import shutil
from datetime import datetime


@shared_task()
def sync_google_drive_folder(FOLDER_ID, LOCAL_DIR):
    if os.path.exists(LOCAL_DIR):
        shutil.rmtree(LOCAL_DIR)

    # Recreate the local directory
    os.makedirs(LOCAL_DIR, exist_ok=True)

    # Trigger Google Drive folder sync
    drive_api = GoogleDriveAPI()

    drive_api.fetch_and_download_files_recursive(FOLDER_ID, LOCAL_DIR)


@shared_task
def precompute_embeddings_task():
    from .views import precompute_embeddings

    try:
        LOCAL_DIR = 'downloaded_files'
        precompute_embeddings(LOCAL_DIR, force_reindex=True)
        print("Precomputed embeddings successfully.")
    except Exception as e:
        print(f"Error during precomputing embeddings: {e}")


@shared_task
def reset_daily_tokens():
    """
    This task runs at midnight and resets yesterday's tokens while updating previous tokens.
    """
    today = datetime.now().date()
    from .models import TokenUsage

    token_usages = TokenUsage.objects.all()

    for token_usage in token_usages:
        # If last saved date is not today, handle rollover
        if token_usage.date < today:
            days_gap = (today - token_usage.date).days

            if days_gap == 1:
                # Normal rollover: Move today's tokens to yesterday's
                token_usage.chatgpt_previous_token += token_usage.chatgpt_yesterday_token
                token_usage.embedding_previous_token += token_usage.embedding_yesterday_token

                # Move today's tokens to yesterday's
                token_usage.chatgpt_yesterday_token = token_usage.chatgpt_today_token
                token_usage.embedding_yesterday_token = token_usage.embedding_today_token
            else:
                # If it's been more than a day, move all past tokens to "previous"
                token_usage.chatgpt_previous_token += token_usage.chatgpt_today_token + \
                    token_usage.chatgpt_yesterday_token
                token_usage.embedding_previous_token += token_usage.embedding_today_token + \
                    token_usage.embedding_yesterday_token

                # Reset yesterday's tokens
                token_usage.chatgpt_yesterday_token = 0
                token_usage.embedding_yesterday_token = 0

            # Reset today's tokens
            token_usage.chatgpt_today_token = 0
            token_usage.embedding_today_token = 0

            # Update the date
            token_usage.date = today
            token_usage.save()
