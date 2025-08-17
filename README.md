# OpenAIChatbot
An AI-powered chatbot that answers user queries by retrieving information from a given dataset. It uses OpenAI for natural language understanding and Qdrant as a vector database to store and manage embeddings, ensuring accurate and context-aware responses.

# ------------------------
# Django & Environment
# ------------------------
ENV=dev
SECRET_KEY=your_django_secret_key
DEBUG=True

# ------------------------
# Database
# ------------------------
DATABASE=True         # True for MySQL, False for SQLite
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_NAME=your_db_name

# ------------------------
# Email (Gmail SMTP)
# ------------------------
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_email_app_password
DEFAULT_FROM_EMAIL=your_email@gmail.com

# ------------------------
# OpenAI API
# ------------------------
OPEN_API_KEY=your_openai_api_key

# ------------------------
# Docker
# ------------------------
DOCKER=True

# ------------------------
# Google OAuth
# ------------------------
CLIENT_ID=your_google_client_id
CLIENT_SECRET=your_google_client_secret
GOOGLE=False

# ------------------------
# Live / HTTPS
# ------------------------
LIVE=False

# ------------------------
# Cron Job
# ------------------------
CRON_HOUR=11
CRON_MINUTE=0
TIME_ZONE=America/New_York

# ------------------------
# Qdrant
# ------------------------
QDRANT_URL=http://localhost:6333

# ------------------------
# Google Drive
# ------------------------
DRIVE_SCOPE=https://www.googleapis.com/auth/drive.readonly

# ------------------------
# How to activate environment & migrate
# ------------------------
# 1. Activate virtual environment:
#    Windows: call env\Scripts\activate
#    Linux/macOS: source env/bin/activate
#
# 2. Run migrations:
#    python manage.py makemigrations
#    python manage.py migrate
#
# 3. Run the server:
#    python manage.py runserver 0.0.0.0:8000
#
# Optional: To run on a specific port, change 8000 to your desired port