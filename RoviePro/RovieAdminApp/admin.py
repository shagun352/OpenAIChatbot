from django.contrib import admin
from RovieApp.models import RovieUser
from .models import ContactUs,ChatBotColor
# Register your models here.
admin.site.register(RovieUser)
admin.site.register(ContactUs)
admin.site.register(ChatBotColor)

