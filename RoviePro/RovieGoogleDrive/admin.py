from django.contrib import admin
from .models import ThreadModel,ThreadQAResponse,TokenUsage

admin.site.register(ThreadModel)
admin.site.register(ThreadQAResponse)
admin.site.register(TokenUsage)
