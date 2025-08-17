import os
import csv
import mimetypes
import pdfplumber
import magic
import docx

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload


from pdf2image import convert_from_path
import pytesseract
from .text_convert import ExcelToTextConverter, DoctorScheduleParser

import logging
logging.basicConfig(
    filename='app.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
SCOPES = ['https://www.googleapis.com/auth/drive.readonly']


class GoogleDriveAPI:
    def __init__(self):
        self.creds = None
        if os.path.exists('token.json'):
            self.creds = Credentials.from_authorized_user_file(
                'token.json', SCOPES)

        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    'credentials.json', SCOPES)
                self.creds = flow.run_local_server(port=0)
            with open('token.json', 'w') as token:
                token.write(self.creds.to_json())

        self.service = build('drive', 'v3', credentials=self.creds)

    def list_files_and_folders(self, folder_id):

        query = f"'{folder_id}' in parents and trashed=false"
        results = self.service.files().list(
            q=query,
            fields="files(id, name, mimeType)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True
        ).execute()
        return results.get('files', [])

    def download_file(self, file_id, file_name, mime_type, local_path):
        """Download file from Google Drive, exporting if necessary."""

        # If the file is a Google Docs format, export it
        export_mime_types = {
            "application/vnd.google-apps.document": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.google-apps.spreadsheet": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.google-apps.presentation": "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        }

        if mime_type in export_mime_types:
            export_mime_type = export_mime_types[mime_type]
            request = self.service.files().export_media(
                fileId=file_id, mimeType=export_mime_type)

            # Ensure proper file extension for exported files
            file_extension = mimetypes.guess_extension(
                export_mime_type) or ".unknown"
            local_path = f"{os.path.splitext(local_path)[0]}{file_extension}"
        else:
            request = self.service.files().get_media(fileId=file_id)

        with open(local_path, "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()

        if os.path.exists(local_path):
            print(f"Downloaded: {file_name}")
            return local_path
        else:
            print(f"Failed to download: {file_name}")
            return None

    def fetch_and_download_files_recursive(self, folder_id, local_dir):

        os.makedirs(local_dir, exist_ok=True)

        # Initialize Google Drive API
        drive_api = GoogleDriveAPI()

        # List all items (files & folders) in the given folder
        items = drive_api.list_files_and_folders(folder_id)

        if not items:

            return

        for item in items:
            item_name = item['name']
            item_id = item['id']
            item_type = item['mimeType']

            if item_type == 'application/vnd.google-apps.folder':
                if item_name.startswith("_") or item_name.startswith("."):

                    continue
                self.fetch_and_download_files_recursive(item_id, local_dir)
            else:
                file_path = os.path.join(local_dir, item_name)

                downloaded_path = drive_api.download_file(
                    item_id, item_name, item_type, file_path)

                if downloaded_path:
                    extract_file_content(downloaded_path)


def extract_file_content(file_path):
    """Extract text content from various file types and save to a .txt file."""

    # Step 1: Check if file exists
    if not os.path.exists(file_path):

        logger.error(f"File not found: {file_path}")
        return None

    # Step 2: Detect MIME type
    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type is None:
        try:

            mime_type = magic.Magic(mime=True).from_file(file_path)
        except ImportError:
            logger.error(
                "Missing `python-magic` package for MIME type detection.")
            return None

    try:
        file_name_without_ext, _ = os.path.splitext(file_path)
        output_file_path = f"{file_name_without_ext}_extracted.txt"

        # Extract only the file name (not the full path) for comparison
        file_name = os.path.basename(file_path)

        with open(output_file_path, 'w', encoding='utf-8') as output_file:

            # Step 3: Process PDF
            if mime_type == "application/pdf":
                logger.info("Processing PDF...")
                try:
                    with pdfplumber.open(file_path) as pdf:
                        all_text = ""
                        for page_number, page in enumerate(pdf.pages, start=1):
                            page_text = page.extract_text()
                            if page_text:
                                output_file.write(
                                    f"Page {page_number}:\n{page_text}\n\n")
                                all_text += page_text

                    if not all_text.strip():
                        raise ValueError(
                            "No extractable text found, falling back to OCR.")
                except Exception as e:
                    logger.error(
                        f"Error with pdfplumber: {e}. Falling back to OCR.")
                    images = convert_from_path(file_path, dpi=300)
                    for page_number, image in enumerate(images, start=1):
                        ocr_text = pytesseract.image_to_string(
                            image, lang='eng')
                        output_file.write(
                            f"Page {page_number}:\n{ocr_text}\n\n")

            # Step 4: Process Word Documents
            elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                doc = docx.Document(file_path)
                for para in doc.paragraphs:
                    output_file.write(para.text + "\n")

            # Step 5: Process Excel Files
            elif mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
                if "DOCTOR CLINIC SCHEDULE" in file_name.upper():  # Match file name dynamically
                    logger.info("Processing doctor clinic schedule...")
                    converter = DoctorScheduleParser(file_path)
                    converter.process_all_sheets()
                    with open(output_file_path, 'w') as output_file:
                        output_file.write('\n'.join(converter.output_lines))
                else:
                    logger.info("Processing a regular Excel file...")
                    converter = ExcelToTextConverter()
                    with open(output_file_path, 'w') as output_file:
                        converter.process_file(file_path, output_file)
            elif mime_type == "text/csv":
                logger.info("Processing CSV file...")
                with open(file_path, newline='', encoding='utf-8') as csvfile:
                    reader = csv.reader(csvfile)
                    for row in reader:
                        output_file.write(', '.join(row) + '\n')

            else:
                logger.error(f"Unsupported file type: {mime_type}. Skipping.")

        return output_file_path

    except Exception as e:
        logger.error(f"Error extracting content from {file_path}: {e}")
        return None
