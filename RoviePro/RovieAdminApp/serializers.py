from rest_framework import serializers
from RovieApp.models import RovieUser
from django.core.exceptions import ValidationError
import re


class SignupSerializer(serializers.ModelSerializer):
    email = serializers.CharField()
    img = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = RovieUser
        fields = ['email', 'password', 'first_name', 'last_name', 'username',
                  'postion', 'location', 'img', 'phone_number', 'country_code']

    def validate_email(self, value):
        """
        Validate if the email is valid and either doesn't exist or exists as a soft-deleted user.
        """

        user = RovieUser.objects.filter(email=value, is_deleted=True).first()

        if user:

            return value
        elif RovieUser.objects.filter(email=value, is_deleted=False).exists():
            raise ValidationError(
                "This email is already exists.")

        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, value):
            raise ValidationError(
                "Invalid email format. Please enter a valid email address.")

        return value

    def validate_password(self, value):
        """
        Validate that the password is at least 8 characters long.
        """
        if len(value) < 8 or not re.search(r'[A-Z]', value) or not re.search(r'[a-z]', value) or \
                not re.search(r'[0-9]', value) or not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
            raise ValidationError(
                "Password Should contain minimum 8 characters, Atleast One Uppercase letter , One lower Case letter , one special Character and one Digit"
            )

        return value

    def validate_first_name(self, value):
        """
        Ensure first name is provided and has at least 2 characters.
        """
        value = value.strip()
        if not len(value.strip()):
            raise ValidationError("Please enter the first name.")

        if not re.match(r'^[A-Za-z]+( [A-Za-z]+)*$', value):
            raise ValidationError(
                "First name can only contain alphabetic characters.")
        return value

    def validate_last_name(self, value):
        """
        Ensure last name is provided and has at least 2 characters.
        """
        value = value.strip()
        if not len(value.strip()):
            raise ValidationError("Please enter the last name.")

        if not re.match(r'^[A-Za-z]+( [A-Za-z]+)*$', value):
            raise ValidationError(
                "Last name can only contain alphabetic characters.")
        return value

    def validate_postion(self, value):
        """
        Ensure position is provided.
        """
        # if not value or value.strip() == "":
        #     raise ValidationError("Position field is required.")

        words = value.strip().split()
        if len(words) > 10:
            raise ValidationError('Maximum words of position is 10 ')

        return value

    def validate_location(self, value):
        """
        Ensure location is provided.
        # """
        # if not value or value.strip() == "":
        #     raise ValidationError("Location field is required.")

        words = value.strip().split()
        if len(words) > 10:
            raise ValidationError('Maximum words allowed is 10 ')
        return value

    def validate_img(self, value):
        """
        Additional validation for the img field.
        Ensure it's not empty and has a valid file format.
        """
        if not value:
            raise ValidationError(
                "No file was uploaded. Please upload an image.")

        valid_extensions = ['jpg', 'jpeg', 'png']
        if not value.name.split('.')[-1].lower() in valid_extensions:
            raise ValidationError("Only JPG, JPEG, and PNG files are allowed.")

        max_file_size = 5 * 1024 * 1024
        if value.size > max_file_size:
            raise ValidationError("The file size must not exceed 5 MB.")

        return value

    def validate_phone_number(self, value):
        """
        Validate phone number (7-15 digits only).
        """
        value = value.strip()

        if not value:
            return value

        if not re.match(r'^\d{7,15}$', value):
            raise ValidationError(
                "Phone number must be between 7 and 15 digits and contain only numbers.")

        return value

    def create(self, validated_data):
        password = validated_data.pop('password')

        # Check if there is a soft-deleted user with the same email
        existing_user = RovieUser.objects.filter(
            email=validated_data['email'], is_deleted=True).first()

        if existing_user:

            for field, value in validated_data.items():
                setattr(existing_user, field, value)

            existing_user.set_password(password)

            existing_user.is_deleted = False
            existing_user.save()

            return existing_user
        else:

            user = RovieUser(**validated_data)
            user.set_password(password)
            user.save()
            return user
