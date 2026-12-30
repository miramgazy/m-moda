import re
import secrets

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from psycopg import sql


USERNAME_RE = re.compile(r'^[a-z][a-z0-9_]{1,40}$')
PASSWORD_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'


def generate_strong_password() -> str:
    groups = [
        ''.join(secrets.choice(PASSWORD_ALPHABET) for _ in range(5))
        for _ in range(4)
    ]
    return '-'.join(groups)


class Command(BaseCommand):
    help = (
        'Создаёт или обновляет отдельного пользователя PostgreSQL для агента печати '
        'с минимально необходимыми правами (orders, order_items, print_agents).'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            default='mmoda_print_agent',
            help='Имя роли PostgreSQL (по умолчанию: mmoda_print_agent)',
        )
        parser.add_argument(
            '--password',
            default='',
            help='Пароль пользователя (если не задан — генерируется автоматически)',
        )
        parser.add_argument(
            '--rotate-password',
            action='store_true',
            help='Сгенерировать и установить новый пароль, если пользователь уже существует',
        )

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError(
                f'Команда поддерживается только для PostgreSQL (текущая БД: {connection.vendor}).'
            )

        username = (options['username'] or '').strip()
        if not USERNAME_RE.match(username):
            raise CommandError(
                'Некорректное имя пользователя. Используйте строчные латинские буквы, '
                'цифры и "_" (начиная с буквы, длина 2–41 символ).'
            )

        explicit_password = (options['password'] or '').strip()
        rotate_password = bool(options['rotate_password'])
        db_name = connection.settings_dict['NAME']
        role_id = sql.Identifier(username)
        db_id = sql.Identifier(db_name)

        generated_or_set_password = None

        with connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', [username])
            role_exists = cursor.fetchone() is not None

            if not role_exists:
                password = explicit_password or generate_strong_password()
                generated_or_set_password = password
                cursor.execute(
                    sql.SQL(
                        'CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
                        'NOINHERIT NOREPLICATION CONNECTION LIMIT 10 PASSWORD {}'
                    ).format(role_id, sql.Literal(password))
                )
                self.stdout.write(self.style.SUCCESS(f'Создан пользователь PostgreSQL: {username}'))
            else:
                if explicit_password or rotate_password:
                    password = explicit_password or generate_strong_password()
                    generated_or_set_password = password
                    cursor.execute(
                        sql.SQL(
                            'ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
                            'NOINHERIT NOREPLICATION CONNECTION LIMIT 10 PASSWORD {}'
                        ).format(role_id, sql.Literal(password))
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f'Обновлён пароль пользователя PostgreSQL: {username}')
                    )
                else:
                    cursor.execute(
                        sql.SQL(
                            'ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
                            'NOINHERIT NOREPLICATION CONNECTION LIMIT 10'
                        ).format(role_id)
                    )
                    self.stdout.write(
                        f'Пользователь PostgreSQL «{username}» уже существует — обновляем только права '
                        '(для смены пароля добавьте --rotate-password).'
                    )

            # Strip any excess privileges first, then grant strictly what Print Agent needs
            statements = [
                sql.SQL('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}').format(role_id),
                sql.SQL('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {}').format(role_id),
                sql.SQL('REVOKE CREATE ON SCHEMA public FROM {}').format(role_id),
                sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(db_id, role_id),
                sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(role_id),
                sql.SQL('GRANT SELECT ON TABLE public.orders, public.order_items TO {}').format(role_id),
                sql.SQL(
                    'GRANT UPDATE (is_printed, printed_at, reprint_requested, print_error, updated_at) '
                    'ON TABLE public.orders TO {}'
                ).format(role_id),
                sql.SQL('GRANT SELECT, INSERT, UPDATE ON TABLE public.print_agents TO {}').format(role_id),
            ]
            for stmt in statements:
                cursor.execute(stmt)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('Права агента печати успешно настроены:'))
        self.stdout.write(f'  Database : {db_name}')
        self.stdout.write(f'  Username : {username}')
        if generated_or_set_password:
            self.stdout.write(f'  Password : {generated_or_set_password}')
        self.stdout.write('  Разрешено:')
        self.stdout.write('    - public.orders      : SELECT + UPDATE только полей печати (is_printed, printed_at, reprint_requested, print_error, updated_at)')
        self.stdout.write('    - public.order_items : только SELECT')
        self.stdout.write('    - public.print_agents: SELECT, INSERT, UPDATE (heartbeat и статус)')
        self.stdout.write('  Запрещено:')
        self.stdout.write('    - чтение/изменение auth_user, telegram_settings, products, categories, store_settings, customer_profiles')
        self.stdout.write('    - DELETE/INSERT в orders и изменение сумм/статусов заказов')
