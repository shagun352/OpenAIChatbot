from django.db import models
from RovieApp.models import RovieUser


class Policies(models.Model):
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    user = models.OneToOneField(RovieUser,
                                on_delete=models.CASCADE,
                                related_name="policies")

    def __str__(self):
        return f"{self.user} - {self.updated_at}"

    class Meta:
        verbose_name_plural = "policies"


class TermsAndConditions(models.Model):
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    user = models.OneToOneField(RovieUser,
                                on_delete=models.CASCADE,
                                related_name="terms_and_conditions")

    def __str__(self):
        return f"{self.user} - {self.updated_at}"

    class Meta:
        verbose_name_plural = "terms_and_conditions"


class ContactUs(models.Model):
    name = models.CharField(max_length=50)
    email = models.EmailField(max_length=50)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.email}"


class ChatBotColor(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    logo_color = models.CharField(max_length=20, default="#FFFFFF")
