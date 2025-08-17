from django.shortcuts import redirect
from django.urls import reverse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth import get_user_model
import requests
from django.core.files.base import ContentFile
from django.contrib import messages
import hashlib
from allauth.exceptions import ImmediateHttpResponse


class MySocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        extra_data = sociallogin.account.extra_data
        access_token = sociallogin.token.token

        # Extracting data from the social login
        email = extra_data.get('email')
        name = extra_data.get('name')
        picture = extra_data.get('picture')
        phone_number = extra_data.get('phoneNumbers')

        people_api_url = "https://people.googleapis.com/v1/people/me?personFields=phoneNumbers"
        headers = {
            "Authorization": f"Bearer {access_token}"
        }
        response = requests.get(people_api_url, headers=headers)
        if response.status_code == 200:
            person_data = response.json()
            phone_numbers = person_data.get("phoneNumbers", [])
            if phone_numbers:
                phone_number = phone_numbers[0].get(
                    "value")  # Get the first phone number

            else:
                print("No phone numbers found.")
        else:
            print("Failed to fetch phone numbers:",
                  response.status_code, response.text)

        if email:
            user_model = get_user_model()
            try:
                # Check if the user already exists
                user = user_model.objects.get(email=email)

                if user.is_deleted:
                    messages.error(
                        request, "Your account has been deleted by the admin. Please contact support.")
                    raise ImmediateHttpResponse(
                        redirect(reverse('login_employee')))
                if not user.is_active:
                    return redirect(reverse('login_employee'))
                else:
                    # Update user details
                    if name:
                        first_name, last_name = self.split_name(name)
                        user.first_name = first_name
                        user.last_name = last_name
                    if picture:
                        self.update_profile_image(user, picture)
                    user.save()
                    sociallogin.connect(request, user)
            except user_model.DoesNotExist:
                # Create a new user
                first_name, last_name = self.split_name(
                    name) if name else ('', '')
                user = user_model.objects.create(
                    email=email,
                    username=email.split('@')[0],
                    first_name=first_name,
                    last_name=last_name,
                )
                if picture:
                    self.update_profile_image(user, picture)
                user.save()
                sociallogin.connect(request, user)

    @staticmethod
    def split_name(name):
        """Split full name into first and last names."""
        names = name.split(' ', 1)
        first_name = names[0]
        last_name = names[1] if len(names) > 1 else ''
        return first_name, last_name

    @staticmethod
    def update_profile_image(user, picture_url):
        """
        Download and save the profile picture to the user's ImageField only if it's different.
        Ignore default images when checking for duplicates.
        """
        if picture_url:
            try:
                # Download the new image content
                response = requests.get(picture_url)
                if response.status_code != 200:

                    return

                new_image_content = response.content
                new_image_hash = hashlib.md5(new_image_content).hexdigest()
                # Check if the user already has an actual image (not the default placeholder)
                if user.img and "default" not in user.img.url:
                    # Compare with the existing image content
                    existing_image_path = user.img.path  # Path to the current image file
                    with open(existing_image_path, 'rb') as existing_image_file:
                        existing_image_content = existing_image_file.read()
                        existing_image_hash = hashlib.md5(
                            existing_image_content).hexdigest()

                    # Compare hashes
                    if new_image_hash == existing_image_hash:

                        return

                # Save the new profile picture if it's different or there is no valid image
                file_name = f"{user.username}_profile.jpg"
                user.img.save(file_name, ContentFile(
                    new_image_content), save=False)
                print(f"Profile picture updated for user: {user.username}")

            except Exception as e:
                print(f"Error handling profile picture: {e}")
