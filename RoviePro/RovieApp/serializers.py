from rest_framework import serializers
from .models import RovieUser


class RovieUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = RovieUser
        # either list all fields:
        fields = '__all__'
        # —or pick specific ones for your API:
        # fields = [
        #     'id', 'email', 'first_name', 'last_name',
        #     'username', 'role', 'city', 'img',
        #     'created_at', 'updated_at',
        # ]
