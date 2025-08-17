import json
from django.core.management.base import BaseCommand
from RovieApp.models import RovieUser
from RovieApp.serializers import RovieUserSerializer


class Command(BaseCommand):
    help = "Export RovieUser data to a JSON file"

    def handle(self, *args, **kwargs):
        users = RovieUser.objects.filter(is_deleted=False)
        serializer = RovieUserSerializer(users, many=True)
        data = serializer.data

        with open('rovie_users_export.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

        self.stdout.write(self.style.SUCCESS(
            'Successfully exported users to rovie_users_export.json'))
