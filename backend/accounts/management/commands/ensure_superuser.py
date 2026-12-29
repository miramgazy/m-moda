import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = (
        'Идемпотентно создаёт суперадмина из переменных окружения '
        'DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL, DJANGO_SUPERUSER_PASSWORD '
        '(или из аргументов командной строки).'
    )

    def add_arguments(self, parser):
        parser.add_argument('--username', default='', help='Логин суперадмина')
        parser.add_argument('--email', default='', help='Email суперадмина')
        parser.add_argument('--password', default='', help='Пароль суперадмина')
        parser.add_argument(
            '--update-password',
            action='store_true',
            help='Обновить пароль и права, если пользователь уже существует',
        )

    def handle(self, *args, **options):
        username = (options['username'] or os.environ.get('DJANGO_SUPERUSER_USERNAME', '')).strip()
        email = (options['email'] or os.environ.get('DJANGO_SUPERUSER_EMAIL', '')).strip()
        password = (options['password'] or os.environ.get('DJANGO_SUPERUSER_PASSWORD', '')).strip()
        update_password = options['update_password']

        if not username or not password:
            self.stdout.write('DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD не заданы — пропуск.')
            return

        existing = User.objects.filter(username=username).first()
        if existing is not None:
            if update_password:
                existing.is_staff = True
                existing.is_superuser = True
                existing.is_active = True
                if email:
                    existing.email = email
                existing.set_password(password)
                existing.save()
                self.stdout.write(
                    self.style.SUCCESS(f'Суперадмин «{username}» обновлён.')
                )
            else:
                self.stdout.write(
                    f'Суперадмин «{username}» уже существует — пропуск.'
                )
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(self.style.SUCCESS(f'Суперадмин «{username}» успешно создан.'))
