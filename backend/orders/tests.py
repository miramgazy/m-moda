from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.authentication import generate_customer_tokens
from accounts.models import CustomerProfile
from catalog.models import Category, DeliverySetting, Product
from orders.models import Order
from telegram_bot.client import TelegramAPIError
from telegram_bot.models import TelegramBotSettings


class CatalogDeliveryAndOrdersTests(APITestCase):
    def setUp(self):
        self.cat_dresses = Category.objects.create(name='Платья', slug='dresses', sort_order=1)
        self.cat_suits = Category.objects.create(name='Костюмы', slug='suits', sort_order=2)

        self.prod_in_stock = Product.objects.create(
            article='MM-001',
            name='Платье Амира',
            colors='Чёрный, Бежевый',
            sizes='S, M, L',
            price=Decimal('25000.00'),
            category=self.cat_dresses,
            stock_quantity=5,
            initial_quantity=10,
            is_active=True,
        )
        self.prod_xs_only = Product.objects.create(
            article='MM-002',
            name='Костюм XS',
            colors='Белый',
            sizes='XS, XL',
            price=Decimal('35000.00'),
            category=self.cat_suits,
            stock_quantity=3,
            initial_quantity=3,
            is_active=True,
        )
        self.prod_out_of_stock = Product.objects.create(
            article='MM-003',
            name='Платье Ясмин',
            colors='Изумрудный',
            sizes='M',
            price=Decimal('30000.00'),
            category=self.cat_dresses,
            stock_quantity=0,
            initial_quantity=4,
            is_active=True,
        )

        DeliverySetting.objects.create(
            delivery_type=DeliverySetting.DELIVERY_PICKUP,
            min_quantity=1,
            max_quantity=100,
            cost=Decimal('0.00'),
        )
        DeliverySetting.objects.create(
            delivery_type=DeliverySetting.DELIVERY_MAIL,
            min_quantity=1,
            max_quantity=2,
            cost=Decimal('1500.00'),
        )
        DeliverySetting.objects.create(
            delivery_type=DeliverySetting.DELIVERY_MAIL,
            min_quantity=3,
            max_quantity=5,
            cost=Decimal('2500.00'),
        )

        self.bot_settings = TelegramBotSettings.get_solo()
        self.bot_settings.bot_token = '123456:TESTTOKEN'
        self.bot_settings.bot_username = 'mmoda_test_bot'
        self.bot_settings.manager_chat_ids = '800001, 800002'
        self.bot_settings.is_active = True
        self.bot_settings.save()

        self.customer = CustomerProfile.objects.create(
            telegram_user_id=400001,
            telegram_username='client_one',
            phone='+77015556677',
            first_name='Динара',
            last_name='Касымова',
            delivery_type='mail',
            delivery_city='Алматы',
            delivery_postal_code='050000',
            delivery_address='ул. Абая 10',
            onboarding_completed=True,
        )
        self.new_customer = CustomerProfile.objects.create(
            telegram_user_id=400002,
            phone='+77018889900',
            onboarding_completed=False,
        )

    def test_public_catalog_filters_and_out_of_stock_visibility(self):
        # All 3 active products visible to guest (including stock_quantity=0)
        resp = self.client.get(reverse('catalog-products'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 3)

        # Filter in_stock=true excludes out-of-stock product
        in_stock_resp = self.client.get(reverse('catalog-products'), {'in_stock': 'true'})
        self.assertEqual(len(in_stock_resp.data), 2)

        # Exact size filter: 'S' must match MM-001, NOT MM-002 ('XS, XL')
        size_resp = self.client.get(reverse('catalog-products'), {'size': 'S'})
        self.assertEqual(len(size_resp.data), 1)
        self.assertEqual(size_resp.data[0]['article'], 'MM-001')

        # Search by article
        search_resp = self.client.get(reverse('catalog-products'), {'search': 'MM-003'})
        self.assertEqual(len(search_resp.data), 1)
        self.assertFalse(search_resp.data[0]['in_stock'])

    def test_delivery_calculation_exact_and_fallback(self):
        url = reverse('delivery-calculate')
        r1 = self.client.get(url, {'delivery_type': 'mail', 'quantity': 2})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(Decimal(r1.data['cost']), Decimal('1500.00'))

        # Quantity 10 exceeds max_quantity=5 -> fallback to highest min_quantity <= 10 (cost 2500)
        r2 = self.client.get(url, {'delivery_type': 'mail', 'quantity': 10})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(Decimal(r2.data['cost']), Decimal('2500.00'))

        r3 = self.client.get(url, {'delivery_type': 'pickup', 'quantity': 3})
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(Decimal(r3.data['cost']), Decimal('0.00'))

    def test_order_denied_for_guest_and_non_onboarded(self):
        payload = {
            'items': [{'product_id': str(self.prod_in_stock.id), 'quantity': 1}],
            'delivery': {'type': 'pickup'},
        }
        # Guest -> 401
        self.assertEqual(self.client.post(reverse('order-create'), payload, format='json').status_code, 401)

        # Non-onboarded customer -> 403
        tokens = generate_customer_tokens(self.new_customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        self.assertEqual(self.client.post(reverse('order-create'), payload, format='json').status_code, 403)

    @patch('telegram_bot.notifications.TelegramClient.send_message')
    def test_atomic_order_creation_stock_deduction_and_notifications(self, mock_send):
        tokens = generate_customer_tokens(self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')

        payload = {
            'items': [
                {
                    'product_id': str(self.prod_in_stock.id),
                    'quantity': 2,
                    'selected_color': 'Чёрный',
                    'selected_size': 'M',
                },
                {
                    'product_id': str(self.prod_in_stock.id),
                    'quantity': 1,
                    'selected_color': 'Бежевый',
                    'selected_size': 'L',
                },
            ],
            'customer': {'first_name': 'Динара', 'last_name': 'Касымова'},
            'delivery': {
                'type': 'mail',
                'city': 'Шымкент',
                'postal_code': '160000',
                'address': 'ул. Тауке хана 5',
            },
            'save_address_to_profile': True,
        }

        resp = self.client.post(reverse('order-create'), payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Decimal(resp.data['items_total']), Decimal('75000.00'))
        self.assertEqual(Decimal(resp.data['delivery_cost']), Decimal('2500.00'))
        self.assertEqual(Decimal(resp.data['total_amount']), Decimal('77500.00'))
        self.assertEqual(len(resp.data['items']), 2)

        # Stock reduced from 5 to 2 (2 + 1)
        self.prod_in_stock.refresh_from_db()
        self.assertEqual(self.prod_in_stock.stock_quantity, 2)

        # Profile address updated
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.delivery_city, 'Шымкент')

        # Notifications sent to 1 customer + 2 managers = 3 calls
        self.assertEqual(mock_send.call_count, 3)
        chat_ids = [call.kwargs['chat_id'] for call in mock_send.call_args_list]
        self.assertIn(400001, chat_ids)
        self.assertIn('800001', chat_ids)
        self.assertIn('800002', chat_ids)

        # Customer sees order in /api/orders/my/
        my_resp = self.client.get(reverse('orders-my'))
        self.assertEqual(my_resp.status_code, 200)
        self.assertEqual(len(my_resp.data), 1)
        self.assertEqual(my_resp.data[0]['order_number'], resp.data['order_number'])

    def test_order_rejected_when_insufficient_stock(self):
        tokens = generate_customer_tokens(self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')

        # Requesting 4 + 2 = 6 when stock is 5 must fail atomically
        payload = {
            'items': [
                {'product_id': str(self.prod_in_stock.id), 'quantity': 4, 'selected_color': 'Чёрный'},
                {'product_id': str(self.prod_in_stock.id), 'quantity': 2, 'selected_color': 'Бежевый'},
            ],
            'delivery': {'type': 'pickup'},
        }
        resp = self.client.post(reverse('order-create'), payload, format='json')
        self.assertEqual(resp.status_code, 400)
        self.prod_in_stock.refresh_from_db()
        self.assertEqual(self.prod_in_stock.stock_quantity, 5)
        self.assertEqual(Order.objects.count(), 0)

    @patch('telegram_bot.notifications.TelegramClient.send_message')
    def test_telegram_failure_does_not_rollback_order(self, mock_send):
        mock_send.side_effect = TelegramAPIError('Telegram down')
        tokens = generate_customer_tokens(self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')

        payload = {
            'items': [{'product_id': str(self.prod_in_stock.id), 'quantity': 1}],
            'delivery': {'type': 'pickup'},
        }
        resp = self.client.post(reverse('order-create'), payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
        self.prod_in_stock.refresh_from_db()
        self.assertEqual(self.prod_in_stock.stock_quantity, 4)

    def test_seed_initial_data_command(self):
        call_command('seed_initial_data', '--with-samples')
        self.assertTrue(Product.objects.filter(stock_quantity=0).exists())
        self.assertTrue(DeliverySetting.objects.filter(delivery_type='pickup').exists())
        self.assertTrue(DeliverySetting.objects.filter(delivery_type='mail').exists())

    def test_seed_complex_coffee_with_gallery(self):
        import tempfile
        from django.test import override_settings

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                call_command('seed_initial_data', '--with-complex-coffee')
                coffee = Product.objects.get(article='MM-CC-001')
                self.assertEqual(coffee.price, Decimal('40000.00'))
                self.assertTrue(bool(coffee.image))
                self.assertGreaterEqual(coffee.gallery_images.count(), 7)

                resp = self.client.get(reverse('catalog-product-detail', args=[coffee.id]))
                self.assertEqual(resp.status_code, 200)
                self.assertGreaterEqual(len(resp.data['gallery_images']), 7)

    def test_health_endpoint_and_unfold_admin_pages(self):
        from django.contrib.auth import get_user_model

        health_resp = self.client.get(reverse('health-check'))
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.data['status'], 'ok')
        self.assertEqual(health_resp.data['database'], 'connected')

        User = get_user_model()
        superuser = User.objects.create_superuser(
            username='root_admin',
            email='admin@medinamoda.kz',
            password='rootpassword123',
        )
        self.client.force_login(superuser)

        for admin_url in (
            '/administrator/',
            '/administrator/catalog/category/',
            '/administrator/catalog/product/',
            '/administrator/catalog/deliverysetting/',
            '/administrator/catalog/storesettings/',
            '/administrator/accounts/customerprofile/',
            '/administrator/accounts/telegramauthsession/',
            '/administrator/orders/order/',
            '/administrator/orders/printagent/',
            '/administrator/telegram_bot/telegrambotsettings/',
        ):
            resp = self.client.get(admin_url)
            self.assertEqual(resp.status_code, 200, f'Admin page failed: {admin_url}')

    def test_print_agent_online_offline_and_admin_api(self):
        from datetime import timedelta
        from django.contrib.auth import get_user_model
        from django.utils import timezone
        from orders.models import PrintAgent

        now = timezone.now()
        online_agent = PrintAgent.objects.create(
            agent_id='agent-almaty-1',
            name='Касса Алматы',
            hostname='DESKTOP-MM01',
            status=PrintAgent.STATUS_ONLINE,
            print_mode=PrintAgent.MODE_LABEL,
            label_size='100x150 мм',
            printer_name='Xprinter XP-365B',
            auto_print_enabled=True,
            last_heartbeat_at=now - timedelta(seconds=10),
        )
        stale_agent = PrintAgent.objects.create(
            agent_id='agent-astana-1',
            name='Склад Астана',
            status=PrintAgent.STATUS_ONLINE,
            print_mode=PrintAgent.MODE_RECEIPT,
            last_heartbeat_at=now - timedelta(seconds=90),
        )
        offline_agent = PrintAgent.objects.create(
            agent_id='agent-stopped-1',
            name='Остановленный агент',
            status=PrintAgent.STATUS_OFFLINE,
            last_heartbeat_at=now,
        )

        self.assertTrue(online_agent.is_online)
        self.assertEqual(online_agent.effective_status, PrintAgent.STATUS_ONLINE)
        self.assertFalse(stale_agent.is_online)
        self.assertEqual(stale_agent.effective_status, PrintAgent.STATUS_OFFLINE)
        self.assertFalse(offline_agent.is_online)

        # Admin API requires superuser JWT
        url = reverse('admin-print-agents')
        self.assertEqual(self.client.get(url).status_code, 401)

        User = get_user_model()
        User.objects.create_superuser(
            username='print_admin',
            email='print@medinamoda.kz',
            password='strongpassword123',
        )
        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'print_admin', 'password': 'strongpassword123'},
            format='json',
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {login_resp.data["access"]}')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 3)
        by_id = {a['agent_id']: a for a in resp.data}
        self.assertTrue(by_id['agent-almaty-1']['is_online'])
        self.assertEqual(by_id['agent-almaty-1']['print_mode'], 'label')
        self.assertEqual(by_id['agent-almaty-1']['label_size'], '100x150 мм')
        self.assertFalse(by_id['agent-astana-1']['is_online'])
        self.assertFalse(by_id['agent-stopped-1']['is_online'])

    def test_store_social_settings_public_and_admin_api(self):
        from django.contrib.auth import get_user_model

        # Empty by default
        pub1 = self.client.get(reverse('public-store-settings'))
        self.assertEqual(pub1.status_code, 200)
        self.assertEqual(pub1.data['instagram_url'], '')
        self.assertEqual(pub1.data['tiktok_url'], '')
        self.assertEqual(pub1.data['whatsapp_url'], '')

        # Admin endpoint protected
        admin_url = reverse('admin-store-settings')
        self.assertEqual(self.client.put(admin_url, {'instagram_url': '@mmoda'}, format='json').status_code, 401)

        User = get_user_model()
        User.objects.create_superuser(
            username='social_admin',
            email='social@medinamoda.kz',
            password='strongpassword123',
        )
        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'social_admin', 'password': 'strongpassword123'},
            format='json',
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {login_resp.data["access"]}')

        put_resp = self.client.put(
            admin_url,
            {
                'pickup_city': 'Астана',
                'pickup_postal_code': '010000',
                'pickup_address': 'пр. Мангилик Ел 20, бутик MEDINA',
                'instagram_url': '@medina_moda_kz',
                'tiktok_url': '@medina_moda_kz',
                'whatsapp_phone': '8 (701) 555-44-33',
            },
            format='json',
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(put_resp.data['pickup_city'], 'Астана')
        self.assertEqual(put_resp.data['pickup_postal_code'], '010000')
        self.assertEqual(put_resp.data['pickup_address'], 'пр. Мангилик Ел 20, бутик MEDINA')
        self.assertEqual(put_resp.data['instagram_url'], 'https://instagram.com/medina_moda_kz')
        self.assertEqual(put_resp.data['tiktok_url'], 'https://www.tiktok.com/@medina_moda_kz')
        self.assertEqual(put_resp.data['whatsapp_url'], 'https://wa.me/77015554433')

        # Public store settings and delivery settings reflect updated pickup address
        self.client.credentials()
        pub2 = self.client.get(reverse('public-store-settings'))
        self.assertEqual(pub2.data['whatsapp_url'], 'https://wa.me/77015554433')
        self.assertEqual(pub2.data['pickup_city'], 'Астана')
        self.assertEqual(pub2.data['pickup_address'], 'пр. Мангилик Ел 20, бутик MEDINA')

        delivery_pub = self.client.get(reverse('delivery-settings'))
        self.assertEqual(delivery_pub.status_code, 200)
        self.assertEqual(delivery_pub.data['pickup_address']['city'], 'Астана')
        self.assertEqual(delivery_pub.data['pickup_address']['postal_code'], '010000')
        self.assertEqual(delivery_pub.data['pickup_address']['address'], 'пр. Мангилик Ел 20, бутик MEDINA')

        # New pickup order automatically receives the admin-configured pickup address
        tokens = generate_customer_tokens(self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        with patch('telegram_bot.notifications.TelegramClient.send_message'):
            order_resp = self.client.post(
                reverse('order-create'),
                {
                    'items': [{'product_id': str(self.prod_in_stock.id), 'quantity': 1}],
                    'delivery': {'type': 'pickup', 'city': '', 'postal_code': '', 'address': ''},
                },
                format='json',
            )
        self.assertEqual(order_resp.status_code, 201)
        self.assertEqual(order_resp.data['delivery_city'], 'Астана')
        self.assertEqual(order_resp.data['delivery_postal_code'], '010000')
        self.assertEqual(order_resp.data['delivery_address'], 'пр. Мангилик Ел 20, бутик MEDINA')

    @patch('telegram_bot.client.TelegramClient.send_message')
    def test_scanner_auth_bot_command_and_tracking_assignment(self, mock_send):
        import hashlib
        import hmac
        import json
        import time
        from urllib.parse import urlencode
        from django.contrib.auth import get_user_model
        from accounts.models import AdminTelegramLink
        from telegram_bot.handler import TelegramBotHandler

        def build_signed_init_data(tg_user_id: int, bot_token: str) -> str:
            params = {
                'auth_date': str(int(time.time())),
                'query_id': 'AAHdF6IQAAAAAN0XohDhrOrc',
                'user': json.dumps({'id': tg_user_id, 'first_name': 'Manager'}, separators=(',', ':')),
            }
            data_check_string = '\n'.join(f'{k}={params[k]}' for k in sorted(params.keys()))
            secret_key = hmac.new(b'WebAppData', bot_token.encode('utf-8'), hashlib.sha256).digest()
            params['hash'] = hmac.new(
                secret_key, data_check_string.encode('utf-8'), hashlib.sha256
            ).hexdigest()
            return urlencode(params)

        self.bot_settings.public_base_url = 'https://catalog.medinamoda.kz'
        self.bot_settings.save()

        User = get_user_model()
        manager = User.objects.create_user(
            username='sales_mgr_1',
            password='ManagerPassword123',
            is_staff=True,
            is_superuser=False,
        )
        AdminTelegramLink.objects.create(user=manager, telegram_user_id=950001)

        # 1. Bot /scanner command: denied for regular customer, allowed with web_app button for manager
        handler = TelegramBotHandler(self.bot_settings)
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 400001},
                    'from': {'id': 400001},
                    'text': '/scanner',
                }
            }
        )
        self.assertIn('Доступ запрещён', mock_send.call_args.kwargs['text'])
        self.assertIsNone(mock_send.call_args.kwargs.get('reply_markup'))

        mock_send.reset_mock()
        handler.handle_update(
            {
                'message': {
                    'chat': {'id': 950001},
                    'from': {'id': 950001},
                    'text': '/scanner',
                }
            }
        )
        kb = mock_send.call_args.kwargs['reply_markup']['inline_keyboard']
        self.assertEqual(kb[0][0]['web_app']['url'], 'https://catalog.medinamoda.kz/scanner/')

        # 2. Scanner auth endpoint rejects forged initData and non-manager Telegram IDs
        auth_url = reverse('scanner-auth')
        self.assertEqual(
            self.client.post(auth_url, {'init_data': 'user=%7B%22id%22%3A950001%7D&hash=bad'}, format='json').status_code,
            403,
        )
        customer_init = build_signed_init_data(400001, self.bot_settings.bot_token)
        self.assertEqual(
            self.client.post(auth_url, {'init_data': customer_init}, format='json').status_code,
            403,
        )

        # 3. Valid signed initData for Sales Manager returns JWT
        mgr_init = build_signed_init_data(950001, self.bot_settings.bot_token)
        auth_resp = self.client.post(auth_url, {'init_data': mgr_init}, format='json')
        self.assertEqual(auth_resp.status_code, 200)
        scanner_token = auth_resp.data['access']
        self.assertEqual(auth_resp.data['user']['role'], 'sales_manager')

        # 4. Create an order and run 2-step scanner flow
        order = Order.objects.create(
            order_number='MM-20261230-SCAN',
            customer=self.customer,
            customer_name='Динара Касымова',
            customer_phone='+77015556677',
            status=Order.STATUS_NEW,
            delivery_type='mail',
            delivery_city='Алматы',
            delivery_address='ул. Абая 10',
            items_total=Decimal('25000.00'),
            total_amount=Decimal('26500.00'),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {scanner_token}')
        lookup = self.client.get(reverse('scanner-order-lookup-query'), {'code': 'MM-20261230-SCAN'})
        self.assertEqual(lookup.status_code, 200)
        self.assertEqual(lookup.data['customer_name'], 'Динара Касымова')

        # Scanning a random URL with slashes must return clean JSON 404 (never HTML 404)
        url_scan = self.client.get(
            reverse('scanner-order-lookup-query'),
            {'code': 'https://example.com/some/other/qr'},
        )
        self.assertEqual(url_scan.status_code, 404)
        self.assertIn('не найден', url_scan.data['detail'])

        # Accidentally scanning order number as tracking code is rejected
        bad_track = self.client.post(
            reverse('scanner-assign-tracking-body'),
            {'order_number': 'MM-20261230-SCAN', 'tracking_number': 'MM-20261230-SCAN'},
            format='json',
        )
        self.assertEqual(bad_track.status_code, 400)

        # Assign real Kazpost tracking code -> status becomes shipped & customer receives post.kz link
        mock_send.reset_mock()
        ok_track = self.client.post(
            reverse('scanner-assign-tracking-body'),
            {'order_number': 'MM-20261230-SCAN', 'tracking_number': 'ap083440484kz'},
            format='json',
        )
        self.assertEqual(ok_track.status_code, 200)
        self.assertEqual(ok_track.data['tracking_number'], 'AP083440484KZ')
        self.assertEqual(
            ok_track.data['tracking_url'],
            'https://post.kz/services/postal/AP083440484KZ',
        )
        self.assertEqual(ok_track.data['status'], Order.STATUS_SHIPPED)
        self.assertTrue(ok_track.data['telegram_notified'])

        mock_send.assert_called_once()
        notify_kwargs = mock_send.call_args.kwargs
        self.assertEqual(notify_kwargs['chat_id'], 400001)
        self.assertIn('https://post.kz/services/postal/AP083440484KZ', notify_kwargs['text'])
        self.assertEqual(
            notify_kwargs['reply_markup']['inline_keyboard'][0][0]['url'],
            'https://post.kz/services/postal/AP083440484KZ',
        )

    def test_admin_orders_list_filters_search_and_status_update(self):
        from datetime import timedelta
        from django.contrib.auth import get_user_model
        from django.utils import timezone

        User = get_user_model()
        User.objects.create_user(
            username='orders_mgr',
            password='ManagerPassword123',
            is_staff=True,
            is_superuser=False,
        )

        recent_new = Order.objects.create(
            order_number='MM-20261230-AAA1',
            customer=self.customer,
            customer_name='Динара Касымова',
            customer_phone='+77015556677',
            status=Order.STATUS_NEW,
            delivery_type='mail',
            delivery_city='Алматы',
            delivery_address='ул. Абая 10',
            items_total=Decimal('25000.00'),
            total_amount=Decimal('26500.00'),
        )
        recent_shipped = Order.objects.create(
            order_number='MM-20261230-BBB2',
            customer=self.customer,
            customer_name='Алия Нурланова',
            customer_phone='+77021112233',
            status=Order.STATUS_SHIPPED,
            tracking_number='AP083440484KZ',
            delivery_type='mail',
            delivery_city='Астана',
            delivery_address='пр. Туран 5',
            items_total=Decimal('40000.00'),
            total_amount=Decimal('41500.00'),
        )
        old_order = Order.objects.create(
            order_number='MM-20261101-OLD1',
            customer=self.customer,
            customer_name='Старый Клиент',
            customer_phone='+77059990011',
            status=Order.STATUS_NEW,
            delivery_type='pickup',
            items_total=Decimal('10000.00'),
            total_amount=Decimal('10000.00'),
        )
        Order.objects.filter(pk=old_order.pk).update(created_at=timezone.now() - timedelta(days=45))

        url = reverse('admin-orders-list')
        # Guest & regular customer rejected
        self.assertEqual(self.client.get(url).status_code, 401)

        # Login as Sales Manager
        login_resp = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'orders_mgr', 'password': 'ManagerPassword123'},
            format='json',
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {login_resp.data["access"]}')

        # Default 30 days excludes 45-day-old order
        r_default = self.client.get(url)
        self.assertEqual(r_default.status_code, 200)
        self.assertEqual(r_default.data['days'], 30)
        self.assertEqual(r_default.data['total'], 2)
        self.assertEqual(r_default.data['counts']['new'], 1)
        self.assertEqual(r_default.data['counts']['shipped'], 1)

        # Filter by status=shipped
        r_shipped = self.client.get(url, {'status': 'shipped'})
        self.assertEqual(r_shipped.data['total'], 1)
        self.assertEqual(r_shipped.data['results'][0]['order_number'], 'MM-20261230-BBB2')

        # Search by normalized KZ phone (8 701 555 66 77 -> +77015556677)
        r_phone = self.client.get(url, {'search': '8 (701) 555-66-77'})
        self.assertEqual(r_phone.data['total'], 1)
        self.assertEqual(r_phone.data['results'][0]['order_number'], 'MM-20261230-AAA1')

        # Search by customer name
        r_name = self.client.get(url, {'search': 'Нурланова'})
        self.assertEqual(r_name.data['total'], 1)
        self.assertEqual(r_name.data['results'][0]['order_number'], 'MM-20261230-BBB2')

        # days=all includes 45-day-old order
        r_all = self.client.get(url, {'days': 'all'})
        self.assertEqual(r_all.data['total'], 3)

        # Quick status update PATCH
        st_url = reverse('admin-order-status', args=[recent_new.id])
        patch_resp = self.client.patch(st_url, {'status': Order.STATUS_CONFIRMED}, format='json')
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data['status'], Order.STATUS_CONFIRMED)
        recent_new.refresh_from_db()
        self.assertEqual(recent_new.status, Order.STATUS_CONFIRMED)

    @patch('telegram_bot.client.TelegramClient.send_message')
    def test_customer_reviews_premoderation_and_shipped_invite(self, mock_send):
        from django.contrib.auth import get_user_model
        from orders.models import CustomerReview, OrderItem

        self.bot_settings.public_base_url = 'https://catalog.medinamoda.kz'
        self.bot_settings.save()

        User = get_user_model()
        User.objects.create_user(
            username='rev_manager',
            password='ManagerPassword123',
            is_staff=True,
            is_superuser=False,
        )

        order = Order.objects.create(
            order_number='MM-20261231-REV1',
            customer=self.customer,
            customer_name='Динара Касымова',
            customer_phone='+77015556677',
            status=Order.STATUS_NEW,
            delivery_type='pickup',
            delivery_city='Алматы',
            items_total=Decimal('40000.00'),
            total_amount=Decimal('40000.00'),
        )
        OrderItem.objects.create(
            order=order,
            product=self.prod_in_stock,
            product_article=self.prod_in_stock.article,
            product_name=self.prod_in_stock.name,
            product_price=self.prod_in_stock.price,
            quantity=1,
            total_price=self.prod_in_stock.price,
        )

        # 1. Manager manually marks order as 'shipped' -> Telegram sends review invite button
        mgr_login = self.client.post(
            reverse('admin-auth-login'),
            {'username': 'rev_manager', 'password': 'ManagerPassword123'},
            format='json',
        )
        mgr_token = mgr_login.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {mgr_token}')

        ship_resp = self.client.patch(
            reverse('admin-order-status', args=[order.id]),
            {'status': Order.STATUS_SHIPPED},
            format='json',
        )
        self.assertEqual(ship_resp.status_code, 200)
        self.assertTrue(ship_resp.data['telegram_notified'])
        order.refresh_from_db()
        self.assertTrue(order.review_token)

        mock_send.assert_called_once()
        kb = mock_send.call_args.kwargs['reply_markup']['inline_keyboard']
        self.assertEqual(
            kb[0][0]['url'],
            f'https://catalog.medinamoda.kz/reviews?token={order.review_token}',
        )

        # 2. Customer opens review invite link (no login needed) and submits a 5-star review
        self.client.credentials()
        invite_resp = self.client.get(reverse('reviews-invite'), {'token': order.review_token})
        self.assertEqual(invite_resp.status_code, 200)
        self.assertEqual(invite_resp.data['order_number'], 'MM-20261231-REV1')
        self.assertFalse(invite_resp.data['already_reviewed'])

        create_resp = self.client.post(
            reverse('reviews-list-create'),
            {
                'review_token': order.review_token,
                'rating': 5,
                'author_name': 'Динара К.',
                'comment': 'Отличное качество, очень быстрая доставка и вежливый сервис!',
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, 201)
        self.assertEqual(create_resp.data['moderation_status'], CustomerReview.STATUS_PENDING)
        review_id = create_resp.data['id']

        # Duplicate review on same order is rejected
        dup_resp = self.client.post(
            reverse('reviews-list-create'),
            {
                'review_token': order.review_token,
                'rating': 4,
                'comment': 'Второй отзыв на тот же заказ',
            },
            format='json',
        )
        self.assertEqual(dup_resp.status_code, 400)

        # 3. Pending review is NOT visible on public /api/reviews/ yet
        pub_before = self.client.get(reverse('reviews-list-create'))
        self.assertEqual(pub_before.status_code, 200)
        self.assertEqual(pub_before.data['summary']['total_count'], 0)
        self.assertEqual(len(pub_before.data['results']), 0)

        # 4. Sales Manager sees pending review in /api/admin/reviews/ and approves it with reply
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {mgr_token}')
        mod_list = self.client.get(reverse('admin-reviews-list'), {'status': 'pending'})
        self.assertEqual(mod_list.status_code, 200)
        self.assertEqual(mod_list.data['counts']['pending'], 1)
        self.assertEqual(mod_list.data['results'][0]['order_number'], 'MM-20261231-REV1')

        approve_resp = self.client.patch(
            reverse('admin-reviews-detail', args=[review_id]),
            {
                'moderation_status': CustomerReview.STATUS_APPROVED,
                'admin_reply': 'Спасибо, Динара! Будем рады новым заказам!',
            },
            format='json',
        )
        self.assertEqual(approve_resp.status_code, 200)
        self.assertEqual(approve_resp.data['moderation_status'], CustomerReview.STATUS_APPROVED)

        # 5. Approved review now appears publicly with rating summary and store reply
        self.client.credentials()
        pub_after = self.client.get(reverse('reviews-list-create'))
        self.assertEqual(pub_after.status_code, 200)
        self.assertEqual(pub_after.data['summary']['total_count'], 1)
        self.assertEqual(pub_after.data['summary']['average_rating'], 5.0)
        self.assertEqual(pub_after.data['summary']['distribution']['5'], 1)
        self.assertEqual(pub_after.data['results'][0]['author_name'], 'Динара К.')
        self.assertEqual(
            pub_after.data['results'][0]['admin_reply'],
            'Спасибо, Динара! Будем рады новым заказам!',
        )

