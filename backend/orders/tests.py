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

        # Admin API requires staff JWT
        url = reverse('admin-print-agents')
        self.assertEqual(self.client.get(url).status_code, 401)

        User = get_user_model()
        staff = User.objects.create_user(
            username='print_admin',
            password='strongpassword123',
            is_staff=True,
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
        User.objects.create_user(username='social_admin', password='strongpassword123', is_staff=True)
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

