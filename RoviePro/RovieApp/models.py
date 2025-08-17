import os
from django.contrib.auth.models import *
from django.core.validators import *
from django.core.files.base import ContentFile
from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Sum, F
from django.db.models.functions import Greatest
from django.utils import timezone
from datetime import date, timedelta


# Create your models here.

class UserManager(BaseUserManager):
    def create_user(self, email, password=None):
        """
        Creates and saves a User with the given email and password.
        """
        if not email:
            raise ValueError('Users must have an email address')

        user = self.model(
            email=self.normalize_email(email),
        )

        user.set_password(password)
        user.save(using=self._db)
        return user


class RovieUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(email, password, **extra_fields)


class RovieUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=255, blank=True, null=True)
    first_name = models.CharField(max_length=30, blank=True)
    last_name = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verify = models.BooleanField(default=False)
    img = models.ImageField(upload_to='images/')
    acoount_status = models.CharField(max_length=255, blank=True, null=True)
    postion = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=255, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    otp = models.IntegerField(null=True, blank=True)
    role = models.CharField(max_length=100, default="user")
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    phone_number_is_verified = models.BooleanField(default=False)
    phone_number_otp = models.IntegerField(null=True, blank=True)
    country_code = models.CharField(
        max_length=10, blank=True, null=True, default=44)
    created_at = models.DateTimeField(auto_now=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)
    is_notification_read_employee = models.BooleanField(default=False)
    is_notification_read_admin = models.BooleanField(default=False)
    user_permissions = models.ManyToManyField(Permission, verbose_name='user permissions', blank=True,
                                              related_name='RovieUser_set', related_query_name='user')
    groups = models.ManyToManyField(Group, verbose_name='groups', blank=True, related_name='RovieUser_set',
                                    related_query_name='user')

    objects = RovieUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    def _str_(self):
        return self.email

    def soft_delete(self):
        self.is_deleted = True

        self.deleted_at = timezone.now()
        self.save()
        self.chat_rooms.all().delete()
        self.chat_messages.all().delete()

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
    def get_active_user_statistics(cls):
        today = date.today()
     # Total active user
        total_active_user = cls.objects.filter(
            is_active=True,
            is_deleted=False,
            is_staff=False,
        ).count()

        # Format the total active user count
        formatted_total_active_user = cls.format_count(total_active_user)

        active_users_today = cls.objects.filter(
            is_active=True,
            is_deleted=False,
            is_staff=False,
            created_at__date=today
        ).count()

        # Active users today formatted
        formatted_active_users_today = cls.format_count(active_users_today)

        # Active users yesterday
        previous_day = today - timedelta(days=1)
        active_users_yesterday = cls.objects.filter(
            is_active=True,
            is_deleted=False,
            is_staff=False,
            created_at__date=previous_day
        ).count()

        formatted_active_users_yesterday = cls.format_count(
            active_users_yesterday)

        # Calculate the percentage change
        if active_users_yesterday > 0:
            percentage_change = (
                (active_users_today - active_users_yesterday) / active_users_yesterday) * 100
        else:
            percentage_change = 0.0

        if percentage_change > 0:
            active_trend = "up"
        elif percentage_change < 0:
            active_trend = "down"
        else:
            active_trend = None

        return {
            "total_active_users": formatted_total_active_user,
            "active_users_today": formatted_active_users_today,
            "active_users_yesterday": formatted_active_users_yesterday,
            "percentage_change": round(percentage_change, 1),
            "active_trend": active_trend
        }
