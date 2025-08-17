
import uuid
import calendar
from datetime import date, timedelta

from django.db import models
from django.db.models.functions import Cast
from django.db.models import FloatField
from django.db.models import Avg, Sum
from django.utils import timezone

from RovieApp.models import RovieUser


class ThreadModel(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Auto Reviewed', 'Auto Reviewed'),
        ('Reviewed', 'Reviewed')
    ]

    RATING_CHOICES = [
        ('Admin', 'Admin'),
        ('Employee', 'Employee')
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        RovieUser, on_delete=models.CASCADE, related_name='chat_rooms')
    title = models.CharField(max_length=255, default="New Chat")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    rating = models.CharField(max_length=10, default=0)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='Pending')
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    is_rating_done = models.BooleanField(default=False)
    rating_by = models.CharField(
        max_length=30, choices=RATING_CHOICES, null=True, blank=True)
    interaction_feedback = models.CharField(
        max_length=500, null=False, blank=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.user.first_name}-{self.id}"

    def save(self, *args, **kwargs):

        if self.rating == '5' and self.rating_by == 'Employee':
            self.status = 'Auto Reviewed'
        elif self.rating == '5' and self.rating_by == 'Admin':
            self.status = 'Reviewed'
        elif self.rating_by == 'Admin':
            self.status = 'Reviewed'
        elif not self.status or self.status == 'Pending':
            self.status = 'Pending'

        super().save(*args, **kwargs)

    @classmethod
    def get_rating_statistics(cls):
        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        active_chat_rooms = cls.objects.filter(is_active=True)
        total_rating = active_chat_rooms.aggregate(Sum('rating'))[
            'rating__sum']

        today_ratings = active_chat_rooms.filter(created_at__date=today).annotate(
            rating_float=Cast('rating', FloatField())
        ).aggregate(avg_rating=Avg('rating_float'))

        today_avg_rating = today_ratings['avg_rating'] or 0

    # Yesterday rating
        yesterday_ratings = active_chat_rooms.filter(created_at__date=yesterday).annotate(
            rating_float=Cast('rating', FloatField())
        ).aggregate(avg_rating=Avg('rating_float'))
        yesterday_avg_rating = yesterday_ratings['avg_rating'] or 0

    # Total  rating
        total_ratings = active_chat_rooms.annotate(
            rating_float=Cast('rating', FloatField())
        ).aggregate(avg_rating=Avg('rating_float'))
        total_avg_rating = total_ratings['avg_rating'] or 0

        if yesterday_avg_rating == 0:
            percentage_change = 0.0
        else:
            percentage_change = (
                (today_avg_rating - yesterday_avg_rating) / yesterday_avg_rating) * 100

    # Determine rating trend
        if percentage_change > 0:
            rating_trend = "up"
        elif percentage_change < 0:
            rating_trend = "down"
        else:
            rating_trend = None
        return {
            "total_avg_rating": round(total_avg_rating, 4),
            "percentage_change": round(percentage_change, 1),
            "rating_trend": rating_trend,
        }


class ThreadQAResponse(models.Model):
    chat_room = models.ForeignKey(
        ThreadModel, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey(
        RovieUser, on_delete=models.CASCADE, related_name='chat_messages')
    query = models.TextField()
    response = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    query_created_at = models.DateTimeField(null=True, blank=True)
    response_created_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['timestamp']

    @staticmethod
    def format_count(count):
        """Helper function to format large numbers."""
        if count >= 1_000_000:
            return f"{count / 1_000_000:.1f}M"
        elif count >= 1_000:
            return f"{count / 1_000:.1f}K"
        else:
            return str(count)

    @classmethod
    def get_message_statistics(cls):
        today = date.today()
        yesterday = today - timedelta(days=1)
        today_messages = cls.objects.filter(created_at__date=today).count()
        yesterday_messages = cls.objects.filter(
            created_at__date=yesterday).count()

        total_messages = cls.objects.count()
        # Format the count of messages
        formatted_today_messages = cls.format_count(today_messages)
        formatted_total_messages = cls.format_count(total_messages)

        if yesterday_messages == 0:
            percentage_change = 0.0
        else:
            percentage_change = (
                (today_messages - yesterday_messages) / yesterday_messages) * 100

        # Determine trend
        if percentage_change > 0:
            message_trend = "up"
        elif percentage_change < 0:
            message_trend = "down"
        else:
            message_trend = None
        return {
            "today_messages": formatted_today_messages,
            "total_messages":  formatted_total_messages,
            "percentage_change": round(percentage_change, 1),
            "message_trend": message_trend
        }


class TokenUsage(models.Model):
    user = models.ForeignKey(RovieUser, on_delete=models.CASCADE)
    date = models.DateField(auto_now_add=True)
    chatgpt_today_token = models.IntegerField(default=0)
    embedding_today_token = models.IntegerField(default=0)
    chatgpt_previous_token = models.IntegerField(default=0)
    embedding_previous_token = models.IntegerField(default=0)
    chatgpt_yesterday_token = models.IntegerField(default=0)
    embedding_yesterday_token = models.IntegerField(default=0)

    def reset_today_tokens(self):
        """
        Reset today's tokens to zero.
        """
        self.chatgpt_today_token = 0
        self.embedding_today_token = 0
        self.save()

    @classmethod
    def get_all_users_total_tokens(cls):
        """
         Get the total token count for all users (sum of all tokens).
        """
        today = timezone.now().date()

        total_chatgpt_today = 0
        total_embedding_today = 0
        total_chatgpt_previous = 0
        total_embedding_previous = 0
        total_chatgpt_yesterday = 0
        total_embedding_yesterday = 0
        total_chatgpt_token = 0
        total_embedding_token = 0

    # Iterate over all TokenUsage records and aggregate token counts
        for token_usage in cls.objects.all():
            print(
                f"DEBUG: Date: {token_usage.date}, ChatGPT Today: {token_usage.chatgpt_today_token}, Embedding Today: {token_usage.embedding_today_token}")

            if token_usage.date == today:
                total_chatgpt_today += token_usage.chatgpt_today_token
                total_embedding_today += token_usage.embedding_today_token

            total_chatgpt_yesterday += token_usage.chatgpt_yesterday_token
            total_embedding_yesterday += token_usage.embedding_yesterday_token

            total_chatgpt_previous += token_usage.chatgpt_previous_token
            total_embedding_previous += token_usage.embedding_previous_token

            total_chatgpt_token += token_usage.chatgpt_today_token + \
                token_usage.chatgpt_previous_token
            total_embedding_token += token_usage.embedding_today_token + \
                token_usage.embedding_previous_token

        return {
            "total_chatgpt_today": total_chatgpt_today,
            "total_embedding_today": total_embedding_today,
            "total_chatgpt_previous": total_chatgpt_previous,
            "total_embedding_previous": total_embedding_previous,
            "total_chatgpt_yesterday": total_chatgpt_yesterday,
            "total_embedding_yesterday": total_embedding_yesterday,
            "total_chatgpt_token": total_chatgpt_token,
            "total_embedding_token": total_embedding_token
        }

    def __str__(self):
        return f"{self.user.first_name} - {self.date}"

    # Cost per token for 1M tokens
    CHATGPT_COST_PER_TOKEN = 0.15 / 1_000_000
    EMBEDDING_COST_PER_TOKEN = 0.10 / 1_000_000

    @classmethod
    def get_calculate_total_cost_statistics(cls, total_chatgpt_token, total_embedding_token, total_chatgpt_yesterday, total_embedding_yesterday, total_chatgpt_today, total_embedding_today):
        """
        Calculate the total cost for tokens used so far (today + previous).
        """
        # Calculate costs
        chatgpt_cost = total_chatgpt_token * cls.CHATGPT_COST_PER_TOKEN
        embedding_cost = total_embedding_token * cls.EMBEDDING_COST_PER_TOKEN

        current_cost = chatgpt_cost + embedding_cost

        # Percentage change
        total_cost_yesterday = (total_chatgpt_yesterday * cls.CHATGPT_COST_PER_TOKEN) + (
            total_embedding_yesterday * cls.EMBEDDING_COST_PER_TOKEN)

        total_cost_today = (total_chatgpt_today * cls.CHATGPT_COST_PER_TOKEN) + \
            (total_embedding_today * cls.EMBEDDING_COST_PER_TOKEN)

        if total_cost_yesterday == 0:
            percentage_change = 0.0
        else:
            percentage_change = (
                (total_cost_today-total_cost_yesterday) / total_cost_yesterday) * 100

        # Determine trend
        if percentage_change > 0:
            current_cost_trend = "up"
        elif percentage_change < 0:
            current_cost_trend = "down"
        else:
            current_cost_trend = None
        return {
            "current_cost": round(current_cost, 4),
            "percentage_change": round(percentage_change, 1),
            "current_cost_trend": current_cost_trend,

        }

    @classmethod
    def get_calculate_project_cost_statistics(cls, total_chatgpt_token, total_embedding_token, total_chatgpt_yesterday, total_embedding_yesterday, total_chatgpt_today, total_embedding_today):
        """
        Calculate the projected cost for the full month based on the current cost and remaining days.
        """
        today = date.today()
        total_days_in_month = calendar.monthrange(today.year, today.month)[1]
        current_day = today.day

        total_cost = cls.get_calculate_total_cost_statistics(
            total_chatgpt_token,
            total_embedding_token,
            total_chatgpt_yesterday,
            total_embedding_yesterday,
            total_chatgpt_today,
            total_embedding_today
        )
        current_cost = total_cost["current_cost"]

      # Projected cost for the full month
        if current_day == 0:
            project_cost = 0
        elif current_day == total_days_in_month:
            project_cost = current_cost
        else:
            project_cost = (current_cost / current_day) * total_days_in_month

        # Percentage change
        total_yesterday_cost = (total_chatgpt_yesterday * cls.CHATGPT_COST_PER_TOKEN) + (
            total_embedding_yesterday * cls.EMBEDDING_COST_PER_TOKEN)
        total_today_cost = (total_chatgpt_today * cls.CHATGPT_COST_PER_TOKEN) + \
            (total_embedding_today * cls.EMBEDDING_COST_PER_TOKEN)
        if total_yesterday_cost == 0:
            percentage_change = 0.0
        else:
            percentage_change = (
                (total_today_cost-total_yesterday_cost) / total_yesterday_cost) * 100

        # Determine trend
        if percentage_change > 0:
            project_cost_trend = "up"
        elif percentage_change < 0:
            project_cost_trend = "down"
        else:
            project_cost_trend = None

        return {
            "project_cost": round(project_cost, 4),
            "percentage_change": round(percentage_change, 1),
            "project_cost_trend": project_cost_trend
        }
