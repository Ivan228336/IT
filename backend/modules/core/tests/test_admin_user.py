from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()
PASSWORD = "Str0ng!Pass1"
ROLE_FORMSET = {
    "roles-TOTAL_FORMS": "0",
    "roles-INITIAL_FORMS": "0",
    "roles-MIN_NUM_FORMS": "0",
    "roles-MAX_NUM_FORMS": "1000",
}


class UserAdminAddTests(TestCase):
    def setUp(self):
        self.root = User.objects.create_superuser(
            email="root@example.com", password=PASSWORD, username="root"
        )
        self.client.force_login(self.root)

    def test_add_user_form_contains_username(self):
        response = self.client.get("/admin/core/user/add/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="username"')

    def test_add_user_saves_username(self):
        response = self.client.post(
            "/admin/core/user/add/",
            {
                "email": "moderator@example.com",
                "username": "moderator1",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "usable_password": "true",
                **ROLE_FORMSET,
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email="moderator@example.com")
        self.assertEqual(user.username, "moderator1")
        self.assertTrue(user.is_active)

    def test_add_second_user_with_same_empty_username_is_rejected_by_form(self):
        self.client.post(
            "/admin/core/user/add/",
            {
                "email": "first@example.com",
                "username": "",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "usable_password": "true",
                **ROLE_FORMSET,
            },
        )
        self.assertFalse(User.objects.filter(email="first@example.com").exists())

        self.client.post(
            "/admin/core/user/add/",
            {
                "email": "second@example.com",
                "username": "",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "usable_password": "true",
                **ROLE_FORMSET,
            },
        )
        self.assertFalse(User.objects.filter(email="second@example.com").exists())
