from decimal import Decimal
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from catalog.models import Category, DeliverySetting, Product, ProductGalleryImage

ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / 'seed_assets' / 'complex_coffee'

DEFAULT_DELIVERY_TARIFFS = [
    {
        'delivery_type': DeliverySetting.DELIVERY_PICKUP,
        'min_quantity': 1,
        'max_quantity': 9999,
        'cost': Decimal('0.00'),
    },
    {
        'delivery_type': DeliverySetting.DELIVERY_MAIL,
        'min_quantity': 1,
        'max_quantity': 2,
        'cost': Decimal('1500.00'),
    },
    {
        'delivery_type': DeliverySetting.DELIVERY_MAIL,
        'min_quantity': 3,
        'max_quantity': 5,
        'cost': Decimal('2000.00'),
    },
    {
        'delivery_type': DeliverySetting.DELIVERY_MAIL,
        'min_quantity': 6,
        'max_quantity': 9999,
        'cost': Decimal('0.00'),
    },
]

COMPLEX_COFFEE_DESCRIPTION = """Биологически активная добавка (БАД) премиум-класса с Коллагеном и L-карнитином (производство США). Комплексное воздействие капсул и натурального кофе способствует контролю веса, ускорению обмена веществ, снижению аппетита и формированию подтянутого силуэта.

Комплектация курса:
• 60 капсул на основе натуральных растительных экстрактов
• 30 пакетиков натурального кофе с Коллагеном и L-карнитином (100% зёрна кофе из Северной Америки)

Состав капсул:
Кофе, Гарциния Камбоджийская, Кофеин, Яблочный уксус, Грейпфрут, Лист зелёного чая, Малина, Экстракт семян Фенхеля, Коллаген, L-карнитин.

10 ключевых эффектов комплекса:
1. Контроль веса и снижение избыточной массы тела
2. Нормализация сна и заряд бодрости
3. Сокращение выпадения волос, поддержка упругости кожи и ногтей за счёт коллагена
4. Блокирование аппетита и чувства голода
5. Снижение тяги к сладкому и углеводам
6. Ускорение обмена веществ и жирового метаболизма
7. Борьба с жировыми отложениями в проблемных зонах (бёдра, ягодицы, талия, руки, спина)
8. Выведение токсинов, шлаков и излишков жидкости
9. Уменьшение проявлений целлюлита
10. Комплексный результат без жёстких диет

Способ применения:
• Капсулы: 2 капсулы перед завтраком, запить стаканом тёплой воды.
• Кофе: 1 пакетик перед обедом — растворить в 100 мл горячей воды и перемешать.

Противопоказания:
Беременность, период кормления грудью, возраст до 18 лет и старше 67 лет. Перед применением рекомендуется консультация специалиста.

Сертификация:
Произведено в США в соответствии со стандартом качества GMP (Certificate of Conformance UL Registrar LLC)."""

COMPLEX_COFFEE_GALLERY = [
    ('cover_box_2.webp', 'Упаковка Complex Coffee LK — 60 капсул + 30 пакетиков кофе'),
    ('slide_1.webp', 'О комплексе Complex Coffee LK (Коллаген + L-карнитин)'),
    ('slide_2.webp', 'Состав капсул и схема приёма'),
    ('slide_3.webp', '10 преимуществ натурального комплекса'),
    ('slide_4.webp', 'Кофе из 100% зёрен с Коллагеном и L-карнитином'),
    ('slide_5.webp', 'Действие L-карнитина и Коллагена'),
    ('slide_6.webp', 'Способ применения и противопоказания'),
    ('slide_7.webp', 'Сертификат соответствия GMP (США)'),
]

SAMPLE_CATEGORIES = [
    {
        'name': 'Платья',
        'slug': 'dresses',
        'description': 'Элегантные повседневные и вечерние платья MEDINA MODA',
        'sort_order': 10,
    },
    {
        'name': 'Костюмы',
        'slug': 'suits',
        'description': 'Стильные женские костюмы для офиса и прогулок',
        'sort_order': 20,
    },
    {
        'name': 'Верхняя одежда',
        'slug': 'outerwear',
        'description': 'Тренчи, пальто и кардиганы на каждый сезон',
        'sort_order': 30,
    },
    {
        'name': 'Блузы и рубашки',
        'slug': 'blouses',
        'description': 'Лёгкие блузы и базовые рубашки из натуральных тканей',
        'sort_order': 40,
    },
]

SAMPLE_PRODUCTS = [
    {
        'article': 'MM-DR-001',
        'name': 'Платье миди «Амира» с поясом',
        'description': 'Струящееся платье миди из мягкой вискозы с акцентным поясом и аккуратными манжетами.',
        'colors': 'Изумрудный, Чёрный, Бежевый',
        'sizes': 'S, M, L, XL',
        'price': Decimal('28900.00'),
        'category_slug': 'dresses',
        'stock_quantity': 12,
        'initial_quantity': 15,
        'sort_order': 10,
    },
    {
        'article': 'MM-DR-002',
        'name': 'Вечернее платье «Сафия»',
        'description': 'Изысканное платье свободного кроя с шёлковым блеском для особых случаев.',
        'colors': 'Молочный, Пудровый, Графит',
        'sizes': '42, 44, 46, 48',
        'price': Decimal('36500.00'),
        'category_slug': 'dresses',
        'stock_quantity': 5,
        'initial_quantity': 10,
        'sort_order': 20,
    },
    {
        'article': 'MM-SU-001',
        'name': 'Костюм-двойка «Мадина»',
        'description': 'Классический жакет прямого кроя и широкие брюки с высокой посадкой.',
        'colors': 'Шоколадный, Бежевый, Чёрный',
        'sizes': 'S, M, L',
        'price': Decimal('42000.00'),
        'category_slug': 'suits',
        'stock_quantity': 8,
        'initial_quantity': 10,
        'sort_order': 30,
    },
    {
        'article': 'MM-OU-001',
        'name': 'Тренч классический «Алматы»',
        'description': 'Двубортный тренч из плотного хлопка с водоотталкивающей пропиткой.',
        'colors': 'Кэмел, Оливковый',
        'sizes': 'S, M, L, XL',
        'price': Decimal('54000.00'),
        'category_slug': 'outerwear',
        'stock_quantity': 4,
        'initial_quantity': 6,
        'sort_order': 40,
    },
    {
        'article': 'MM-BL-001',
        'name': 'Рубашка хлопковая «Лейла»',
        'description': 'Свободная базовая рубашка из 100% хлопка с перламутровыми пуговицами.',
        'colors': 'Белый, Голубой, Бежевый',
        'sizes': 'S, M, L',
        'price': Decimal('16900.00'),
        'category_slug': 'blouses',
        'stock_quantity': 18,
        'initial_quantity': 20,
        'sort_order': 50,
    },
    {
        'article': 'MM-DR-003',
        'name': 'Платье-рубашка «Ясмин» (лимитированное)',
        'description': 'Лимитированная коллекция из натурального льна — пример товара со статусом «Нет в наличии».',
        'colors': 'Терракотовый, Бежевый',
        'sizes': 'S, M, L',
        'price': Decimal('31500.00'),
        'category_slug': 'dresses',
        'stock_quantity': 0,
        'initial_quantity': 8,
        'sort_order': 60,
    },
]


class Command(BaseCommand):
    help = 'Загружает начальные тарифы доставки, флагманский товар Complex Coffee LK и/или тестовые товары одежды.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--with-complex-coffee',
            action='store_true',
            help='Создать категорию «Красота и здоровье» и товар Complex Coffee LK (40 000 ₸) с галереей и сертификатом.',
        )
        parser.add_argument(
            '--deactivate-samples',
            action='store_true',
            help='Скрыть (is_active=False) тестовую одежду из каталога, оставив активным основной товар.',
        )
        parser.add_argument(
            '--with-samples',
            action='store_true',
            help='Создать тестовые категории и товары одежды (включая 1 товар с нулевым остатком).',
        )

    def handle(self, *args, **options):
        created_tariffs = 0
        for tariff in DEFAULT_DELIVERY_TARIFFS:
            _, created = DeliverySetting.objects.get_or_create(
                delivery_type=tariff['delivery_type'],
                min_quantity=tariff['min_quantity'],
                max_quantity=tariff['max_quantity'],
                defaults={
                    'cost': tariff['cost'],
                    'is_active': True,
                },
            )
            if created:
                created_tariffs += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Тарифы доставки готовы (создано новых: {created_tariffs}, всего: {DeliverySetting.objects.count()}).'
            )
        )

        if options['deactivate_samples']:
            sample_articles = [p['article'] for p in SAMPLE_PRODUCTS]
            sample_slugs = [c['slug'] for c in SAMPLE_CATEGORIES]
            hidden_p = Product.objects.filter(article__in=sample_articles).update(is_active=False)
            hidden_c = Category.objects.filter(slug__in=sample_slugs).update(is_active=False)
            self.stdout.write(
                self.style.SUCCESS(
                    f'Тестовая одежда скрыта (товаров: {hidden_p}, категорий: {hidden_c}).'
                )
            )

        if options['with_complex_coffee']:
            self._seed_complex_coffee()

        if options['with_samples']:
            self._seed_clothing_samples()

    def _seed_complex_coffee(self):
        category, _ = Category.objects.get_or_create(
            slug='beauty-health',
            defaults={
                'name': 'Красота и здоровье',
                'description': 'Натуральные комплексы для красоты, энергии и контроля веса',
                'sort_order': 1,
                'is_active': True,
            },
        )
        if not category.is_active:
            category.is_active = True
            category.save(update_fields=['is_active'])

        product, created = Product.objects.get_or_create(
            article='MM-CC-001',
            defaults={
                'name': 'Complex Coffee LK — Комплекс с Коллагеном и L-карнитином (60 капсул + 30 кофе)',
                'description': COMPLEX_COFFEE_DESCRIPTION,
                'colors': '',
                'sizes': '',
                'price': Decimal('40000.00'),
                'category': category,
                'stock_quantity': 50,
                'initial_quantity': 50,
                'is_active': True,
                'sort_order': 1,
            },
        )

        cover_path = ASSETS_DIR / 'cover_box.webp'
        if cover_path.exists() and not product.image:
            with cover_path.open('rb') as fp:
                product.image.save('complex_coffee_lk_cover.webp', File(fp), save=True)

        if not product.gallery_images.exists():
            for order_idx, (filename, caption) in enumerate(COMPLEX_COFFEE_GALLERY, start=1):
                file_path = ASSETS_DIR / filename
                if not file_path.exists():
                    continue
                gallery_item = ProductGalleryImage(
                    product=product,
                    caption=caption,
                    sort_order=order_idx * 10,
                )
                with file_path.open('rb') as fp:
                    gallery_item.image.save(f'complex_coffee_{filename}', File(fp), save=True)

        status_text = 'создан' if created else 'уже существует (изображения проверены)'
        self.stdout.write(
            self.style.SUCCESS(
                f'Товар Complex Coffee LK {status_text} (галерея: {product.gallery_images.count()} фото).'
            )
        )

    def _seed_clothing_samples(self):
        categories_by_slug = {}
        created_categories = 0
        for item in SAMPLE_CATEGORIES:
            cat, created = Category.objects.get_or_create(
                slug=item['slug'],
                defaults={
                    'name': item['name'],
                    'description': item['description'],
                    'sort_order': item['sort_order'],
                    'is_active': True,
                },
            )
            categories_by_slug[cat.slug] = cat
            if created:
                created_categories += 1

        created_products = 0
        for prod in SAMPLE_PRODUCTS:
            category = categories_by_slug.get(prod['category_slug'])
            _, created = Product.objects.get_or_create(
                article=prod['article'],
                defaults={
                    'name': prod['name'],
                    'description': prod['description'],
                    'colors': prod['colors'],
                    'sizes': prod['sizes'],
                    'price': prod['price'],
                    'category': category,
                    'stock_quantity': prod['stock_quantity'],
                    'initial_quantity': prod['initial_quantity'],
                    'is_active': True,
                    'sort_order': prod['sort_order'],
                },
            )
            if created:
                created_products += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Тестовые данные готовы: категорий +{created_categories} (всего {Category.objects.count()}), '
                f'товаров +{created_products} (всего {Product.objects.count()}).'
            )
        )
