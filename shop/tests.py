from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from shop.forms import CategoryForm, NewsForm, RegisterForm
from shop.models import Category, News, Product, Role, UserProfile


class ShopAccessTests(TestCase):
    def setUp(self):
        client_role = Role.objects.create(code='client', name='Клиент')
        manager_role = Role.objects.create(code='manager', name='Менеджер')
        admin_role = Role.objects.create(code='admin', name='Администратор')
        self.client_user = User.objects.create_user('client', password='ClientTea2026')
        self.manager_user = User.objects.create_user('manager', password='ManagerTea2026')
        self.admin_user = User.objects.create_user('admin', password='AdminTea2026', is_staff=True, is_superuser=True)
        UserProfile.objects.create(user=self.client_user, role=client_role)
        UserProfile.objects.create(user=self.manager_user, role=manager_role)
        UserProfile.objects.create(user=self.admin_user, role=admin_role)

    def test_home_is_public(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Komaru Tea')

    def test_guest_cart_redirects(self):
        response = self.client.get('/cart/')
        self.assertEqual(response.status_code, 302)

    def test_client_sees_cart_manager_does_not(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get('/cart/').status_code, 200)
        self.client.force_login(self.manager_user)
        self.assertEqual(self.client.get('/cart/').status_code, 302)
        self.assertEqual(self.client.get('/orders/manage/').status_code, 200)

    def test_admin_panel_closed_for_client(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get('/panel/').status_code, 302)
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get('/panel/').status_code, 200)

    def test_tea_school_is_public(self):
        response = self.client.get('/school/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Школа чая')
        self.assertContains(response, 'Пролив улуна в гайвани')
        self.assertContains(response, 'lesson-gongfu.mp4')

    def test_catalog_pages(self):
        category = Category.objects.create(name='Китайский чай', description='Описание')
        Product.objects.create(
            category=category,
            name='Лунцзин',
            short_description='Коротко',
            full_description='Полностью',
            price='100.00',
            image='products/longjing.jpg',
        )
        self.assertContains(self.client.get('/catalog/'), 'Китайский чай')
        self.assertContains(self.client.get(f'/catalog/category/{category.pk}/'), 'Лунцзин')

    def test_duplicate_names_are_rejected(self):
        Category.objects.create(name='Китайский чай', description='Описание')
        form = CategoryForm(data={'name': '  китайский чай  ', 'description': 'Ещё'})
        self.assertFalse(form.is_valid())
        self.assertIn('Категория с таким названием уже есть.', form.errors['name'])

        category = Category.objects.get(name='Китайский чай')
        first = Product(
            category=category,
            name='Лунцзин',
            short_description='Коротко',
            full_description='Полностью',
            price='100.00',
            image='products/longjing.jpg',
        )
        first.full_clean()
        first.save()
        duplicate = Product(
            category=category,
            name='лунцзин',
            short_description='Коротко',
            full_description='Полностью',
            price='120.00',
            image='products/longjing.jpg',
        )
        with self.assertRaisesMessage(ValidationError, 'Товар с таким названием уже есть.'):
            duplicate.full_clean()

        News.objects.create(
            title='Новый урожай',
            summary='Кратко',
            text='Текст',
            published_at='2026-03-01',
        )
        news_form = NewsForm(
            data={
                'title': 'новый урожай',
                'summary': 'Другое',
                'text': 'Текст',
                'published_at': '2026-03-02',
            }
        )
        self.assertFalse(news_form.is_valid())
        self.assertIn('Новость с таким заголовком уже есть.', news_form.errors['title'])

        UserProfile.objects.filter(user=self.client_user).update(phone='+7 900 000-00-01')
        self.client_user.email = 'client@komaru-tea.ru'
        self.client_user.save(update_fields=['email'])
        common = {
            'first_name': 'Анна',
            'last_name': 'Иванова',
            'password1': 'UniqueTea2026',
            'password2': 'UniqueTea2026',
        }
        same_login = RegisterForm(data={**common, 'username': 'client', 'email': 'other@komaru-tea.ru', 'phone': '+7 900 111-22-33'})
        same_email = RegisterForm(data={**common, 'username': 'anna', 'email': 'Client@komaru-tea.ru', 'phone': '+7 900 111-22-33'})
        same_phone = RegisterForm(data={**common, 'username': 'anna2', 'email': 'anna2@komaru-tea.ru', 'phone': '+7 900 000-00-01'})
        self.assertFalse(same_login.is_valid())
        self.assertFalse(same_email.is_valid())
        self.assertFalse(same_phone.is_valid())
        self.assertIn('логином', same_login.errors['username'][0])
        self.assertIn('почтой', same_email.errors['email'][0])
        self.assertIn('телефоном', same_phone.errors['phone'][0])
