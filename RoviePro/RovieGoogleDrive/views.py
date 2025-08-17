'''
views for open ai
'''
import re
import time
import os
import hashlib
import logging
import tiktoken

import numpy as np
import openai
import qdrant_client

from qdrant_client.models import VectorParams, Distance, PointStruct
from datetime import datetime, timedelta
from collections import deque
from django.utils import timezone
from django.utils.timezone import now
from django.conf import settings
from django.shortcuts import redirect
from django.contrib import messages
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import ThreadModel, ThreadQAResponse, TokenUsage


logging.basicConfig(
    filename='app.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
openai.api_key = settings.OPEN_API_KEY
SCOPES = [settings.DRIVE_SCOPE]
URL = settings.QDRANT_URL
client = qdrant_client.QdrantClient(url=URL)


# Vector configuration to match OpenAI's embedding size (1536)
VECTOR_SIZE = 1536
COLLECTION_NAME = "test_collection"


def setup_collection():
    """
    Create a Qdrant collection only if it doesn't already exist.
    """
    try:
        existing_collections = [
            col.name for col in client.get_collections().collections]
        if COLLECTION_NAME not in existing_collections:
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=VECTOR_SIZE, distance=Distance.COSINE),
            )
            logger.info(f"Collection {COLLECTION_NAME} created.")
        else:
            logger.info(f"Collection {COLLECTION_NAME} already exists.")
    except Exception as e:
        logger.error(f"Error setting up collection: {e}")


# Function to generate embedding from OpenAI
def generate_embedding(text):
    """
    Generate embeddings for the provided text using OpenAI API.
    """
    try:
        response = openai.Embedding.create(
            model="text-embedding-ada-002",
            input=text,
        )
        embendding_token = response["usage"]["total_tokens"]

        return np.array(response["data"][0]["embedding"]), embendding_token
    except Exception as e:
        logger.error(f"Error generating embedding: {e}")
        return None, 0


# Generate a unique ID for each file
def generate_unique_id(file_path):
    return hashlib.md5(file_path.encode()).hexdigest()


def chunk_text(text, max_tokens=8000):
    encoding = tiktoken.get_encoding("cl100k_base")
    tokens = encoding.encode(text)

    chunks = []
    for i in range(0, len(tokens), max_tokens):
        chunk = tokens[i:i + max_tokens]
        chunks.append(encoding.decode(chunk))

    return chunks


def is_file_indexed(file_path):
    """
    Check if a file's embedding already exists in the Qdrant collection.
    """
    try:
        response = client.search(
            collection_name=COLLECTION_NAME,
            query_filter={
                "must": [{"key": "file_path", "match": {"value": file_path}}]},
            query_vector=[0.0] * VECTOR_SIZE,
            limit=1,
        )
        return len(response) > 0
    except Exception as e:
        logger.error(f"Error checking if file is indexed: {e}")
        return False


def process_file(file_path, force_reindex=False):
    """
    Process a single .txt file and store its embedding in Qdrant.
    If force_reindex is True, reindex the file even if it's already indexed.
    """
    try:

        if not force_reindex and is_file_indexed(file_path):

            return

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        chunks = chunk_text(content)

        for idx, chunk in enumerate(chunks):
            embedding, embedding_token = generate_embedding(chunk)

            if embedding is None:
                continue

            point_id = generate_unique_id(f"{file_path}_chunk_{idx}")

            client.upsert(
                collection_name=COLLECTION_NAME,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=embedding.tolist(),
                        payload={"file_path": file_path,
                                 "chunk_id": idx, "text": chunk},
                    )
                ],
            )

    except Exception as e:
        logger.error(f"Failed to process file {file_path}: {e}")


def delete_existing_embeddings(collection_name=COLLECTION_NAME):
    """
    Delete the existing Qdrant collection, which removes all stored embeddings.
    """
    try:
        if collection_name in [col.name for col in client.get_collections().collections]:
            client.delete_collection(collection_name=collection_name)
            logger.info(f"Collection {collection_name} deleted.")
    except Exception as e:
        logger.error(f"Error deleting collection {collection_name}: {e}")

# Function to precompute embeddings for all files


def precompute_embeddings(directory_path, force_reindex):
    if force_reindex:

        delete_existing_embeddings()
    setup_collection()
    for root, dirs, files in os.walk(directory_path):
        for file in files:
            if file.endswith(".txt"):
                file_path = os.path.join(root, file)

                process_file(file_path, force_reindex=force_reindex)


def detect_smalltalk(message):
    msg = message.lower().strip()

    # Dynamic greeting patterns
    if re.match(r'^(hi+|hey+|hello+|hlo+|heya+|yo+)[!.\s]*$', msg):
        return "Hi there! How can I assist you today?"

    # Casual check for 'how are you'
    if "how are you" in msg:
        return "I'm just a helpful assistant, always ready to help!"

    # Casual thanks and bye
    if re.search(r"\bthank(s| you)?\b", msg):
        return "You're welcome!"
    if re.search(r"\b(bye+|ok+|goodbye|see you)\b", msg):
        return "Goodbye! Let me know if you need anything else."

    return None


# Match query to files based on embeddings in Qdrant
def match_files_to_query(query, collection_name=COLLECTION_NAME):
    query_embedding, embendding_token = generate_embedding(query)
    if query_embedding is None:
        return [], 0

    try:
        # Step 1: Search with a reduced limit
        search_result = client.search(
            collection_name=collection_name,
            query_vector=query_embedding.tolist(),
            limit=20
        )

        file_to_chunks = {}
        for point in search_result:
            file_path = point.payload.get("file_path", "unknown")

            text = point.payload.get("text", "")
            if file_path not in file_to_chunks:
                file_to_chunks[file_path] = []
            file_to_chunks[file_path].append((point.score, text))

        selected_chunks = []
        for chunks in file_to_chunks.values():
            sorted_chunks = sorted(chunks, key=lambda x: -x[0])
            # Only top chunk for faster response
            selected_chunks.append(sorted_chunks[0][1])

        final_chunks = selected_chunks[:15]

        return final_chunks, embendding_token

    except Exception as e:
        logger.error(f"Error searching in collection: {e}")
        return [], 0


file_embedding_cache = {}


def get_file_embedding(file_path):
    if file_path in file_embedding_cache:
        return file_embedding_cache[file_path]

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        embedding, _ = generate_embedding(content)
        file_embedding_cache[file_path] = (embedding, content)
        return embedding, content
    except Exception as e:
        logger.error(f"Failed to embed {file_path}: {e}")
        return None, None


chat_histories = {}

MAX_HISTORY_LENGTH = 5


def search_across_files_with_chatgpt(chunks, question, room_id):
    global chat_histories
    if room_id not in chat_histories:
        chat_histories[room_id] = deque(maxlen=MAX_HISTORY_LENGTH)

    context = "\n\n".join(chunks)

    system_prompt = f"""You are an AI assistant that answers questions strictly based on the provided document snippets:

        {context}

        Instructions before answering:
        1. Check if the user's question includes a **partial name** (e.g., "Dr. Patel") that appears in multiple forms in the document (like Dr. Patel, R.; Dr. Patel, J.; Dr. Patel, V.).
        2. If only a partial name is given and it's ambiguous, ask the user to clarify which one they mean by listing available options.
        3. If the user provides a **full name** (e.g., "Roma Patel", "Dr. Patel, J."), proceed with answering — even if other people share the same last name.
        4. Never guess or combine information across multiple individuals unless the identity is clearly specified.
    """

    model_name = "gpt-4o-mini"
    max_tokens = 3000

    recent_history = list(chat_histories[room_id])[-5:]

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(recent_history)
    messages.append({"role": "user", "content": question})

    try:

        response = openai.ChatCompletion.create(
            model=model_name,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.1,
        )
        answer = response["choices"][0]["message"]["content"].strip()
        total_tokens = response["usage"]["total_tokens"]

        chat_histories[room_id].append({"role": "user", "content": question})
        chat_histories[room_id].append(
            {"role": "assistant", "content": answer})

        return answer, total_tokens

    except openai.error.OpenAIError as e:
        logger.error(f"OpenAI API error: {e}")
        return f"OpenAI API error: {e}", 0
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return f"Unexpected error: {e}", 0


def process_question_with_chatgpt(directory_path, question, room_id):
    """
    Process the question by matching files and answering using ChatGPT.
    """
    smalltalk_reply = detect_smalltalk(question)
    if smalltalk_reply:
        return smalltalk_reply, 0, 0
    precompute_embeddings(directory_path, force_reindex=False)
    chunks, embendding_token = match_files_to_query(question)

    if not chunks:
        return "No files matched the query.", 0, 0

    # FIX: Only unpack two values
    answer, chatgpt_tokens = search_across_files_with_chatgpt(
        chunks, question, room_id)

    return answer, chatgpt_tokens, embendding_token


def update_user_tokens(user, chatgpt_tokens=0, embedding_tokens=0, query_date=None, reset_tokens=False):
    """
    Update token usage for a user, handling day changes dynamically.
    """

    if query_date is None:
        query_date = datetime.now().date()

    try:
        token_usage = TokenUsage.objects.get(user=user)
    except TokenUsage.DoesNotExist:
        token_usage = TokenUsage(user=user, date=query_date)
    if token_usage.date != query_date:
        last_saved_date = token_usage.date
        yesterday = query_date - timedelta(days=1)
        days_gap = (query_date - last_saved_date).days

        if days_gap == 1:
            # Normal rollover: Move today's tokens to yesterday's
            token_usage.chatgpt_previous_token += token_usage.chatgpt_yesterday_token
            token_usage.embedding_previous_token += token_usage.embedding_yesterday_token

            # Move today's tokens to yesterday's
            token_usage.chatgpt_yesterday_token = token_usage.chatgpt_today_token
            token_usage.embedding_yesterday_token = token_usage.embedding_today_token
        else:
            # If there's a gap of 2+ days, accumulate all tokens into 'previous'
            token_usage.chatgpt_previous_token += token_usage.chatgpt_today_token + \
                token_usage.chatgpt_yesterday_token
            token_usage.embedding_previous_token += token_usage.embedding_today_token + \
                token_usage.embedding_yesterday_token

            # Reset yesterday's tokens since it's been more than a day
            token_usage.chatgpt_yesterday_token = 0
            token_usage.embedding_yesterday_token = 0

        # Reset today’s tokens for the new day
        token_usage.chatgpt_today_token = 0
        token_usage.embedding_today_token = 0

        # Update the date
        token_usage.date = query_date

    # Add new tokens for today
    token_usage.chatgpt_today_token += chatgpt_tokens
    token_usage.embedding_today_token += embedding_tokens

    if reset_tokens:
        token_usage.reset_today_tokens()

    token_usage.save()


class FileSearchView(APIView):
    def get(self, request):
        user = request.user
        if not user.is_authenticated:
            return redirect('login_employee')

    def post(self, request):

        room_id = request.POST.get('room_id')
        user = request.user
        if not user.is_authenticated:
            return Response({
                "status": 401,
                "message": "user not authenticated"
            })
        try:
            local_parent_dir = 'downloaded_files'
            search_query = request.data.get('search_query', '')
            if not search_query:
                messages.error(request, 'Please enter a search query')
                return Response({'error': 'Search query is required'}, status=status.HTTP_400_BAD_REQUEST)

            chat_room = ThreadModel.objects.get(id=room_id)
            if not chat_room.is_active:
                chat_room.created_at = timezone.now()
            chat_room.is_active = True
            chat_room.save()

            chat_message = ThreadQAResponse.objects.create(
                chat_room=chat_room,
                user=request.user,
                query=search_query,
                query_created_at=now(),
            )
            final_answer, chatgpt_token, embedding_token = process_question_with_chatgpt(
                local_parent_dir, search_query, room_id)
            chatgpt_token = int(chatgpt_token)
            embedding_token = int(embedding_token)
            update_user_tokens(user, chatgpt_token, embedding_token)
            chat_message.response = final_answer
            chat_message.response_created_at = timezone.now()
            chat_message.save()
            today = datetime.today()
            yesterday = today - timedelta(days=1)
            today_rooms = ThreadModel.objects.filter(
                user=user, is_active=True, created_at__date=today.date(), is_deleted=False
            ).distinct()

            yesterday_rooms = ThreadModel.objects.filter(
                user=user, is_active=True, created_at__date=yesterday.date(), is_deleted=False
            ).distinct()

            previous_rooms = ThreadModel.objects.filter(user=user, is_deleted=False).exclude(
                created_at__date__in=[today.date(), yesterday.date()]
            ).distinct()

            first_five_rooms = ThreadModel.objects.filter(
                user=user, is_active=True, is_deleted=False).distinct().order_by('-created_at')[:5]
            remaining_rooms = ThreadModel.objects.filter(
                user=user, is_active=True, is_deleted=False).distinct().order_by('-created_at')[5:]

            # Prepare rooms data for each category
            rooms_data = {
                'today': self.get_rooms_data(today_rooms),
                'yesterday': self.get_rooms_data(yesterday_rooms),
                'previous': self.get_rooms_data(previous_rooms),
                'first_five': self.get_rooms_data(first_five_rooms),
                'remaining': self.get_rooms_data(remaining_rooms)
            }

            # Return response with the search answer and categorized rooms data
            return Response({
                'result': {
                    'answer': final_answer,
                    'rooms': rooms_data,
                    "room_id": room_id
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({'error': f'An error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get_rooms_data(self, rooms):
        """Helper function to prepare room data with messages."""

        rooms_data = []
        for room in rooms:
            rooms_data.append({
                'id': room.id,
                'rating': room.rating,
                'messages': [{'query': message.query} for message in room.messages.all()],
            })

        return rooms_data
