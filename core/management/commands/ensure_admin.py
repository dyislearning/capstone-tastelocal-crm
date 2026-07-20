from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

DEFAULT_USERNAME = 'admin'
DEFAULT_PASSWORD = 'passywordy'
DEFAULT_EMAIL = 'admin@tastelocal.sg'


class Command(BaseCommand):
    help = 'Create or update the TasteLocal superuser for Django admin (/admin/)'

    def add_arguments(self, parser):
        parser.add_argument('--username', default=DEFAULT_USERNAME)
        parser.add_argument('--password', default=DEFAULT_PASSWORD)
        parser.add_argument('--email', default=DEFAULT_EMAIL)

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        email = options['email']

        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': email},
        )
        user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()

        action = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(
            f'{action} superuser "{username}" — login at /admin/ with the configured password.'
        ))