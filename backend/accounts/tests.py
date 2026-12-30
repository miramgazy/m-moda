from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.authentication import generate_customer_tokens
from accounts.models import CustomerProfile, TelegramAuthSession
from telegram_bot.handler import TelegramBotHandler, normalize_phone
from telegram_bot.models import TelegramBotSettings

User = get_user_model()


class PhoneNormalizationTests(APITestCase):
    def test_normalize_kz_phone_with_leading_8(self):
        self.assertEqual(normalize_phone('8 (701) 555-44-33'), '+77015554433')
        self.assertEqual(normalize_phone('+7 701 555 44 33'), '+77015554433')
        self.assertEqual(normalize_phone('77015554433'), '+77015554433')


class TelegramAuthFlowTests(APITestCase):
    def setUp(self):
        self.bot_settings = TelegramBotSettings.get_solo()
        self.bot_settings.bot_token = '123456:ABCDEF_SECRET_TOKEN_XYZ'
        self.bot_settings.bot_username = 'medinamoda_test_bot'
        self.bot_settings.manager_chat_ids = '900001, 900002'
        self.bot_settings.public_base_url = 'https://catalog.medinamoda.kz'
        self.bot_settings.bot_mode = TelegramBotSettings.MODE_WEBHOOK
        self.bot_settings.is_active = True
        self.bot_settings.save()

    def test_init_returns_503_when_bot_unconfigured(self):
        self.bot_settings.bot_token = ''
        self.bot_settings.save()

        resp = self.client.post(reverse('telegram-auth-init'))
        self.assertEqual(resp.status_code, 503)

    @patch('telegram_bot.handler.TelegramClient.send_message')
    def test_full_telegram_auth_onboarding_and_returning_login(self, mock_send):
        # 1. Init session
        init_resp = self.client.post(reverse('telegram-auth-init'))
        self.assertEqual(init_resp.status_code, 201)
        token = init_resp.data['session_token']
        self.assertIn(f'https://t.me/medinamoda_test_bot?start=auth_{token}', init_resp.data['deep_link'])

        # 2. Check status is pending
        st_resp = self.client.get(reverse('telegram-auth-status'), {'token': token})
        self.assertEqual(st_resp.status_code, 200)
        self.assertEqual(st_resp.data['status'], 'pending')

        # 3. Bot receives /start auth_<token>
        handler = TelegramBotHandler(self.bot_settings)
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555001},
                    'from': {
                        'id': 555001,
                        'username': 'aigul_kz',
                        'first_name': 'Айгуль',
                        'last_name': 'Нурланова',
                    },
                    'text': f'/start auth_{token}',
                }
            }
        )
        session = TelegramAuthSession.objects.get(session_token=token)
        self.assertEqual(session.status, TelegramAuthSession.STATUS_AWAITING_CONTACT)
        self.assertTrue(mock_send.called)
        _, kwargs = mock_send.call_args
        self.assertTrue(kwargs['reply_markup']['keyboard'][0][0]['request_contact'])

        # 4. Forged contact (different user_id) must be rejected
        mock_send.reset_mock()
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555001},
                    'from': {'id': 555001, 'username': 'aigul_kz'},
                    'contact': {
                        'user_id': 999999,
                        'phone_number': '+77019999999',
                    },
                }
            }
        )
        session.refresh_from_db()
        self.assertEqual(session.status, TelegramAuthSession.STATUS_AWAITING_CONTACT)
        self.assertFalse(CustomerProfile.objects.filter(telegram_user_id=555001).exists())

        # 5. Genuine contact is accepted and verified
        mock_send.reset_mock()
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555001},
                    'from': {
                        'id': 555001,
                        'username': 'aigul_kz',
                        'first_name': 'Айгуль',
                        'last_name': 'Нурланова',
                    },
                    'contact': {
                        'user_id': 555001,
                        'phone_number': '87012223344',
                    },
                }
            }
        )
        session.refresh_from_db()
        self.assertEqual(session.status, TelegramAuthSession.STATUS_VERIFIED)
        self.assertEqual(session.phone, '+77012223344')
        # Confirmation + inline button message (2 calls because public_base_url is https)
        self.assertEqual(mock_send.call_count, 2)

        # 6. Polling /status consumes session and issues JWT
        verified_resp = self.client.get(reverse('telegram-auth-status'), {'token': token})
        self.assertEqual(verified_resp.status_code, 200)
        self.assertEqual(verified_resp.data['status'], 'verified')
        self.assertIn('access', verified_resp.data)
        self.assertIn('refresh', verified_resp.data)
        self.assertFalse(verified_resp.data['profile']['onboarding_completed'])
        self.assertEqual(verified_resp.data['profile']['phone'], '+77012223344')

        # Re-consuming via exchange must fail with 400 (already consumed)
        reconsume_resp = self.client.post(reverse('telegram-auth-exchange'), {'token': token}, format='json')
        self.assertEqual(reconsume_resp.status_code, 400)
        self.assertEqual(reconsume_resp.data['status'], 'consumed')

        # 7. Token refresh works for customer JWT
        refresh_resp = self.client.post(
            reverse('token-refresh'),
            {'refresh': verified_resp.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh_resp.status_code, 200)
        self.assertIn('access', refresh_resp.data)

        # 8. Complete onboarding via PUT /api/profile/ (phone cannot be changed)
        access_token = refresh_resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        profile_resp = self.client.put(
            reverse('customer-profile'),
            {
                'first_name': 'Айгуль',
                'last_name': 'Серикова',
                'phone': '+77000000000',
                'delivery_type': 'mail',
                'delivery_city': 'Астана',
                'delivery_postal_code': '010000',
                'delivery_address': 'пр. Туран 15, кв. 42',
            },
            format='json',
        )
        self.assertEqual(profile_resp.status_code, 200)
        self.assertTrue(profile_resp.data['onboarding_completed'])
        self.assertEqual(profile_resp.data['phone'], '+77012223344')
        self.assertEqual(profile_resp.data['delivery_city'], 'Астана')

        # 9. /api/auth/me/ returns updated profile
        me_resp = self.client.get(reverse('auth-me'))
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.data['last_name'], 'Серикова')

        # 10. Returning login via Telegram skips onboarding (onboarding_completed stays True)
        self.client.credentials()
        init2 = self.client.post(reverse('telegram-auth-init'))
        token2 = init2.data['session_token']
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555001},
                    'from': {'id': 555001, 'username': 'aigul_kz'},
                    'text': f'/start auth_{token2}',
                }
            }
        )
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555001},
                    'from': {'id': 555001, 'username': 'aigul_kz'},
                    'contact': {'user_id': 555001, 'phone_number': '+77012223344'},
                }
            }
        )
        ex2 = self.client.post(reverse('telegram-auth-exchange'), {'token': token2}, format='json')
        self.assertEqual(ex2.status_code, 200)
        self.assertTrue(ex2.data['profile']['onboarding_completed'])

    @patch('telegram_bot.handler.TelegramClient.send_message')
    def test_telegram_return_button_works_even_after_background_polling(self, mock_send):
        # 1. Start login session
        init_resp = self.client.post(reverse('telegram-auth-init'))
        self.assertEqual(init_resp.status_code, 201)
        session_token = init_resp.data['session_token']

        # 2. User completes /start + contact in Telegram
        handler = TelegramBotHandler(self.bot_settings)
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555099},
                    'from': {'id': 555099, 'username': 'return_user', 'first_name': 'Алия'},
                    'text': f'/start auth_{session_token}',
                }
            }
        )
        mock_send.reset_mock()
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555099},
                    'from': {'id': 555099, 'username': 'return_user', 'first_name': 'Алия'},
                    'contact': {'user_id': 555099, 'phone_number': '+77019998877'},
                }
            }
        )

        session = TelegramAuthSession.objects.get(session_token=session_token)
        self.assertTrue(session.callback_token)
        self.assertNotEqual(session.callback_token, session.session_token)

        # Inline button URL must carry callback_token
        button_url = mock_send.call_args.kwargs['reply_markup']['inline_keyboard'][0][0]['url']
        self.assertEqual(
            button_url,
            f'https://catalog.medinamoda.kz/auth/callback?token={session.callback_token}',
        )

        # 3. Original browser tab polls /status FIRST and consumes session_token
        poll_resp = self.client.get(reverse('telegram-auth-status'), {'token': session_token})
        self.assertEqual(poll_resp.status_code, 200)
        self.assertEqual(poll_resp.data['status'], 'verified')
        self.assertIn('access', poll_resp.data)

        # 4. User then taps "Return to store" button in Telegram (opens in-app browser / new tab)
        # Exchange with callback_token must STILL succeed!
        cb_resp = self.client.post(
            reverse('telegram-auth-exchange'),
            {'token': session.callback_token},
            format='json',
        )
        self.assertEqual(cb_resp.status_code, 200)
        self.assertEqual(cb_resp.data['status'], 'verified')
        self.assertIn('access', cb_resp.data)
        self.assertEqual(cb_resp.data['profile']['phone'], '+77019998877')

        # 5. Reusing callback_token a second time must be rejected (strict one-time token)
        cb_replay = self.client.post(
            reverse('telegram-auth-exchange'),
            {'token': session.callback_token},
            format='json',
        )
        self.assertEqual(cb_replay.status_code, 400)
        self.assertEqual(cb_replay.data['status'], 'consumed')

        # 6. Reverse order: clicking Telegram button BEFORE original tab polls must also allow both to succeed
        init2 = self.client.post(reverse('telegram-auth-init'))
        token2 = init2.data['session_token']
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555099},
                    'from': {'id': 555099, 'username': 'return_user'},
                    'text': f'/start auth_{token2}',
                }
            }
        )
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 555099},
                    'from': {'id': 555099, 'username': 'return_user'},
                    'contact': {'user_id': 555099, 'phone_number': '+77019998877'},
                }
            }
        )
        session2 = TelegramAuthSession.objects.get(session_token=token2)
        cb2 = self.client.post(
            reverse('telegram-auth-exchange'),
            {'token': session2.callback_token},
            format='json',
        )
        self.assertEqual(cb2.status_code, 200)
        poll2 = self.client.get(reverse('telegram-auth-status'), {'token': token2})
        self.assertEqual(poll2.status_code, 200)
        self.assertEqual(poll2.data['status'], 'verified')

    @patch('telegram_bot.handler.TelegramClient.send_message')
    def test_webhook_secret_validation_and_myid(self, mock_send):
        url = reverse('telegram-webhook')
        update = {
            'message': {
                'chat': {'id': 777123},
                'from': {'id': 777123},
                'text': '/myid',
            }
        }
        # Wrong secret -> 403
        resp_bad = self.client.post(url, update, format='json', HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN='wrong')
        self.assertEqual(resp_bad.status_code, 403)

        # Valid secret -> 200 and sends chat id
        resp_ok = self.client.post(
            url,
            update,
            format='json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.bot_settings.webhook_secret,
        )
        self.assertEqual(resp_ok.status_code, 200)
        mock_send.assert_called_once()
        self.assertIn('777123', mock_send.call_args.kwargs['text'])


class AdminTelegramSettingsTests(APITestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='admin_user',
            password='strongpassword123',
            is_staff=True,
            is_superuser=True,
        )
        self.customer = CustomerProfile.objects.create(
            telegram_user_id=111222,
            phone='+77011112233',
            first_name='Мадина',
            last_name='Алиева',
            onboarding_completed=True,
        )

    def test_admin_settings_protected_from_anonymous_and_customers(self):
        url = reverse('admin-telegram-settings')
        # Anonymous
        self.assertEqual(self.client.get(url).status_code, 401)

        # Customer JWT must not grant access to admin API
        tokens = generate_customer_tokens(self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        resp = self.client.get(url)
        self.assertIn(resp.status_code, (401, 403))

    @patch('telegram_bot.views.TelegramClient.send_message')
    @patch('telegram_bot.views.TelegramClient.set_webhook')
    @patch('telegram_bot.views.TelegramClient.get_me')
    def test_admin_login_update_and_test_bot(self, mock_get_me, mock_set_webhook, mock_send):
        mock_get_me.return_value = {'id': 42, 'username': 'mmoda_shop_bot', 'first_name': 'MMODA'}
        mock_set_webhook.return_value = True
        mock_send.return_value = {'message_id': 1}

        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'admin_user', 'password': 'strongpassword123'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200)
        admin_access = login_resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {admin_access}')

        # PUT settings in webhook mode
        put_resp = self.client.put(
            reverse('admin-telegram-settings'),
            {
                'bot_token': '999888:AAH1234567890XYZ',
                'manager_chat_ids': '123456',
                'public_base_url': 'https://catalog.medinamoda.kz',
                'bot_mode': 'webhook',
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(put_resp.data['bot_username'], 'mmoda_shop_bot')
        self.assertTrue(put_resp.data['has_token'])
        self.assertIn('***', put_resp.data['masked_token'])
        self.assertNotIn('AAH1234567890XYZ', put_resp.data['masked_token'])
        mock_set_webhook.assert_called_once()

        # POST test sends message to manager
        test_resp = self.client.post(reverse('admin-telegram-test'))
        self.assertEqual(test_resp.status_code, 200)
        self.assertTrue(test_resp.data['ok'])
        self.assertEqual(len(test_resp.data['managers']), 1)
        self.assertTrue(test_resp.data['managers'][0]['ok'])
        mock_send.assert_called_once()

    def test_ensure_superuser_command_idempotent(self):
        from django.core.management import call_command

        call_command(
            'ensure_superuser',
            username='miramgazy_test',
            email='miramgazy@medinamoda.kz',
            password='StrongPassword99!',
        )
        user = User.objects.get(username='miramgazy_test')
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password('StrongPassword99!'))

        # Second call without --update-password should not alter password
        call_command(
            'ensure_superuser',
            username='miramgazy_test',
            password='DifferentPassword88!',
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password('StrongPassword99!'))

    def test_superadmin_can_create_and_manage_other_admin_accounts(self):
        # Login as superuser
        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'admin_user', 'password': 'strongpassword123'},
            format='json',
        )
        super_access = login_resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {super_access}')

        # Create a manager account (non-superuser)
        create_resp = self.client.post(
            reverse('admin-users-list-create'),
            {
                'username': 'manager_anna',
                'email': 'anna@medinamoda.kz',
                'first_name': 'Анна',
                'last_name': 'Менеджер',
                'password': 'ManagerPassword123',
                'is_superuser': False,
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, 201)
        self.assertTrue(create_resp.data['is_staff'])
        self.assertFalse(create_resp.data['is_superuser'])
        manager_id = create_resp.data['id']

        # Sales Manager should have scoped Django Admin permissions:
        # orders (view/change, no delete), categories, products — NO telegram_bot / auth / print_agents
        manager_user = User.objects.get(pk=manager_id)
        self.assertTrue(manager_user.has_perm('orders.view_order'))
        self.assertTrue(manager_user.has_perm('orders.change_order'))
        self.assertFalse(manager_user.has_perm('orders.delete_order'))
        self.assertTrue(manager_user.has_perm('catalog.add_category'))
        self.assertTrue(manager_user.has_perm('catalog.change_product'))
        self.assertFalse(manager_user.has_perm('telegram_bot.change_telegrambotsettings'))
        self.assertFalse(manager_user.has_perm('catalog.change_storesettings'))
        self.assertFalse(manager_user.has_perm('orders.view_printagent'))
        self.assertFalse(manager_user.has_perm('auth.add_user'))

        # Superuser cannot delete themselves
        self_del = self.client.delete(reverse('admin-users-detail', args=[self.staff_user.id]))
        self.assertEqual(self_del.status_code, 400)

        # Login as Sales Manager:
        # - CANNOT access Telegram bot settings, Store settings, or Print Agents (403)
        # - CAN create another Sales Manager (201)
        # - CANNOT create or edit a Superuser (403)
        mgr_login = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'manager_anna', 'password': 'ManagerPassword123'},
            format='json',
        )
        self.assertEqual(mgr_login.status_code, 200)
        self.assertEqual(mgr_login.data['user']['role'], 'sales_manager')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {mgr_login.data["access"]}')

        self.assertEqual(self.client.get(reverse('admin-telegram-settings')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin-store-settings')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin-print-agents')).status_code, 403)

        # Can create another Sales Manager
        mgr_create_ok = self.client.post(
            reverse('admin-users-list-create'),
            {
                'username': 'manager_dana',
                'password': 'Password12345',
                'telegram_user_id': 910002,
                'is_superuser': False,
            },
            format='json',
        )
        self.assertEqual(mgr_create_ok.status_code, 201)
        self.assertEqual(mgr_create_ok.data['role'], 'sales_manager')

        # Cannot create a superuser or modify superuser
        mgr_create_super = self.client.post(
            reverse('admin-users-list-create'),
            {'username': 'unauthorized_super', 'password': 'Password12345', 'is_superuser': True},
            format='json',
        )
        self.assertEqual(mgr_create_super.status_code, 403)
        self.assertEqual(
            self.client.patch(
                reverse('admin-users-detail', args=[self.staff_user.id]),
                {'is_active': False},
                format='json',
            ).status_code,
            403,
        )

        # Superuser can update and delete the manager account
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {super_access}')
        patch_resp = self.client.patch(
            reverse('admin-users-detail', args=[manager_id]),
            {'is_active': False},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertFalse(patch_resp.data['is_active'])

        del_resp = self.client.delete(reverse('admin-users-detail', args=[manager_id]))
        self.assertEqual(del_resp.status_code, 204)

    @patch('telegram_bot.handler.TelegramClient.send_message')
    def test_admin_telegram_login_when_telegram_id_linked(self, mock_send):
        from accounts.models import AdminTelegramLink

        bot_settings = TelegramBotSettings.get_solo()
        bot_settings.bot_token = '123456:ADMIN_TG_TOKEN'
        bot_settings.bot_username = 'medinamoda_admin_bot'
        bot_settings.is_active = True
        bot_settings.save()

        # Link staff_user to telegram_user_id 777001 via API
        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'admin_user', 'password': 'strongpassword123'},
            format='json',
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {login_resp.data["access"]}')
        patch_resp = self.client.patch(
            reverse('admin-users-detail', args=[self.staff_user.id]),
            {'telegram_user_id': 777001},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data['telegram_user_id'], 777001)
        self.assertTrue(AdminTelegramLink.objects.filter(user=self.staff_user, telegram_user_id=777001).exists())

        # Clear auth and perform Telegram login via /api/admin/auth/telegram/status/
        self.client.credentials()
        self.client.logout()
        init_resp = self.client.post(reverse('telegram-auth-init'))
        token = init_resp.data['session_token']

        handler = TelegramBotHandler(bot_settings)
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 777001},
                    'from': {'id': 777001, 'username': 'boss_tg'},
                    'text': f'/start auth_{token}',
                }
            }
        )
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 777001},
                    'from': {'id': 777001, 'username': 'boss_tg'},
                    'contact': {'user_id': 777001, 'phone_number': '+77017770001'},
                }
            }
        )

        admin_tg_resp = self.client.get(reverse('admin-telegram-auth-status'), {'token': token})
        self.assertEqual(admin_tg_resp.status_code, 200)
        self.assertEqual(admin_tg_resp.data['status'], 'verified')
        self.assertIn('access', admin_tg_resp.data)
        self.assertEqual(admin_tg_resp.data['user']['username'], 'admin_user')

        # Django Admin session cookie was also set — /administrator/ opens directly (200)
        dj_admin_resp = self.client.get('/administrator/')
        self.assertEqual(dj_admin_resp.status_code, 200)

        # Unlinked Telegram user must be rejected with 403 on admin endpoint
        self.client.logout()
        init2 = self.client.post(reverse('telegram-auth-init'))
        token2 = init2.data['session_token']
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 888002},
                    'from': {'id': 888002},
                    'text': f'/start auth_{token2}',
                }
            }
        )
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 888002},
                    'from': {'id': 888002},
                    'contact': {'user_id': 888002, 'phone_number': '+77018880002'},
                }
            }
        )
        denied_resp = self.client.get(reverse('admin-telegram-auth-status'), {'token': token2})
        self.assertEqual(denied_resp.status_code, 403)

        # Storefront login for linked admin also returns admin_access + profile.is_admin=True
        init3 = self.client.post(reverse('telegram-auth-init'))
        token3 = init3.data['session_token']
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 777001},
                    'from': {'id': 777001},
                    'text': f'/start auth_{token3}',
                }
            }
        )
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 777001},
                    'from': {'id': 777001},
                    'contact': {'user_id': 777001, 'phone_number': '+77017770001'},
                }
            }
        )
        storefront_resp = self.client.get(reverse('telegram-auth-status'), {'token': token3})
        self.assertEqual(storefront_resp.status_code, 200)
        self.assertTrue(storefront_resp.data['profile']['is_admin'])
        self.assertIn('admin_access', storefront_resp.data)
