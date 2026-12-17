from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt

from config.settings import settings
from modules.core.models import User
from modules.product.tests.base import PASSWORD, BaseAPITestCase

SEND_DELAY = "modules.auth_service.utils.send.send_email_task.delay"
GENERATE_PASSWORD = "modules.auth_service.services.v1.user.update.recovery.password_recovery.generate_password"


class HealthTests(BaseAPITestCase):
    def test_health(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content, b"OK")


class RegisterTests(BaseAPITestCase):
    url = "/api/auth/register/"

    def payload(self, **overrides):
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        }
        data.update(overrides)
        return data

    @patch(SEND_DELAY)
    def test_register_success(self, send_mock):
        resp = self.api_post(self.url, self.payload())
        self.assertEqual(resp.status_code, 201, resp.content)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["message"], "User successfully created")

        user = User.objects.get(email="newuser@example.com")
        self.assertFalse(user.is_active)
        self.assertEqual(user.username, "newuser")
        self.assertTrue(user.check_password(PASSWORD))
        send_mock.assert_called_once()

    @patch(SEND_DELAY)
    def test_register_duplicate_email(self, send_mock):
        self.create_user("busy@example.com")
        resp = self.api_post(self.url, self.payload(email="busy@example.com"))
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error"], "Email is busy")
        send_mock.assert_not_called()

    @patch(SEND_DELAY)
    def test_register_duplicate_username(self, send_mock):
        self.create_user("other@example.com", username="busy")
        resp = self.api_post(self.url, self.payload(username="busy"))
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error"], "Username is busy")
        send_mock.assert_not_called()

    @patch(SEND_DELAY)
    def test_register_validation(self, send_mock):
        cases = (
            self.payload(password="weak", confirm_password="weak"),
            self.payload(confirm_password="Str0ng!Pass2"),
            self.payload(email="not-an-email"),
            self.payload(username=""),
        )
        for index, payload in enumerate(cases):
            resp = self.api_post(self.url, payload)
            self.assertEqual(resp.status_code, 422, (index, payload))
        send_mock.assert_not_called()
        self.assertFalse(User.objects.filter(email="newuser@example.com").exists())


class CheckEmailTests(BaseAPITestCase):
    url = "/api/auth/register/check-email"

    def test_available(self):
        resp = self.api_get(self.url, data={"email": "free@example.com"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["available"])
        self.assertIsNone(data["error"])

    def test_busy(self):
        self.create_user("busy@example.com")
        resp = self.api_get(self.url, data={"email": "busy@example.com"})
        self.assertEqual(resp.status_code, 409)
        data = resp.json()
        self.assertFalse(data["available"])
        self.assertEqual(data["error"], "Email is not available")

    def test_invalid_email(self):
        resp = self.api_get(self.url, data={"email": "invalid"})
        self.assertEqual(resp.status_code, 422)


class VerifyTests(BaseAPITestCase):
    url = "/api/auth/verify"

    def make_token(self, user, exp_delta=timedelta(days=1)):
        return jwt.encode(
            {
                "user_id": str(user.id),
                "email": user.email,
                "exp": int((datetime.now(UTC) + exp_delta).timestamp()),
                "iat": int(datetime.now(UTC).timestamp()),
            },
            settings.SECRET_KEY,
            algorithm="HS256",
        )

    def test_verify_success(self):
        user = self.create_user("user@example.com", is_active=False)
        resp = self.api_post(self.url, {"token": self.make_token(user)})
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["message"], "Email confirmed")
        self.assertTrue(data["access"])
        self.assertTrue(data["refresh"])

        user.refresh_from_db()
        self.assertTrue(user.is_active)

        me = self.api_get("/api/auth/me/", token=data["access"])
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "user@example.com")

    def test_verify_invalid_token(self):
        resp = self.api_post(self.url, {"token": "broken"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"], "Недействительная ссылка")

    def test_verify_expired_token(self):
        user = self.create_user("user@example.com", is_active=False)
        resp = self.api_post(self.url, {"token": self.make_token(user, timedelta(days=-1))})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"], "Ссылка устарела")

    def test_verify_unknown_user(self):
        token = jwt.encode(
            {"user_id": "999999", "email": "ghost@example.com", "exp": int((datetime.now(UTC) + timedelta(hours=1)).timestamp())},
            settings.SECRET_KEY,
            algorithm="HS256",
        )
        resp = self.api_post(self.url, {"token": token})
        self.assertEqual(resp.status_code, 404)

    def test_verify_missing_token(self):
        self.assertEqual(self.api_post(self.url, {}).status_code, 422)


class AuthorizationTests(BaseAPITestCase):
    url = "/api/auth/authorization"

    def test_login_success(self):
        user = self.create_user("user@example.com")
        resp = self.api_post(self.url, {"email": "user@example.com", "password": PASSWORD})
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertTrue(data["access"])
        self.assertTrue(data["refresh"])
        self.assertTrue(data["access_exp"])
        self.assertTrue(data["refresh_exp"])

        me = self.api_get("/api/auth/me/", token=data["access"])
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["id"], user.id)

    def test_login_email_case_insensitive(self):
        self.create_user("user@example.com")
        resp = self.api_post(self.url, {"email": "USER@example.com", "password": PASSWORD})
        self.assertEqual(resp.status_code, 200)

    def test_login_wrong_password(self):
        self.create_user("user@example.com")
        resp = self.api_post(self.url, {"email": "user@example.com", "password": "Wr0ng!Pass1"})
        self.assertEqual(resp.status_code, 401)
        self.assertIn("error", resp.json())

    def test_login_unknown_user(self):
        resp = self.api_post(self.url, {"email": "ghost@example.com", "password": PASSWORD})
        self.assertEqual(resp.status_code, 401)

    def test_login_inactive_user(self):
        self.create_user("user@example.com", is_active=False)
        resp = self.api_post(self.url, {"email": "user@example.com", "password": PASSWORD})
        self.assertEqual(resp.status_code, 401)

    def test_login_validation(self):
        resp = self.api_post(self.url, {"email": "bad", "password": PASSWORD})
        self.assertEqual(resp.status_code, 422)
        resp = self.api_post(self.url, {"email": "user@example.com", "password": "weak"})
        self.assertEqual(resp.status_code, 422)


class UpdateTokensTests(BaseAPITestCase):
    url = "/api/auth/update_tokens"

    def test_update_success(self):
        user = self.create_user("user@example.com")
        status, tokens = self.auth_tokens(user)
        resp = self.api_post(self.url, {"refresh": tokens["refresh"]})
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertNotEqual(data["access"], tokens["access"])
        self.assertTrue(data["refresh"])
        me = self.api_get("/api/auth/me/", token=data["access"])
        self.assertEqual(me.status_code, 200)

    def test_update_invalid(self):
        resp = self.api_post(self.url, {"refresh": "invalid-token"})
        self.assertEqual(resp.status_code, 401)

    def test_update_with_access_token(self):
        user = self.create_user("user@example.com")
        status, tokens = self.auth_tokens(user)
        resp = self.api_post(self.url, {"refresh": tokens["access"]})
        self.assertEqual(resp.status_code, 401)

    def test_update_empty_refresh(self):
        resp = self.api_post(self.url, {"refresh": ""})
        self.assertEqual(resp.status_code, 400)

    def test_update_missing_field(self):
        self.assertEqual(self.api_post(self.url, {}).status_code, 422)

    def auth_tokens(self, user):
        from modules.auth_service.utils.token import JWTTokens

        return JWTTokens().create_tokens(user.id)


class LogoutTests(BaseAPITestCase):
    url = "/api/auth/logout"

    def login(self, user):
        from modules.auth_service.utils.token import JWTTokens

        status, tokens = JWTTokens().create_tokens(user.id)
        return tokens

    def test_logout_requires_auth(self):
        self.assertEqual(self.api_post(self.url, {"refresh": "x"}).status_code, 401)

    def test_logout_success_blacklists_tokens(self):
        user = self.create_user("user@example.com")
        tokens = self.login(user)
        resp = self.api_post(self.url, {"refresh": tokens["refresh"]}, token=tokens["access"])
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.json()["success"])

        me = self.api_get("/api/auth/me/", token=tokens["access"])
        self.assertEqual(me.status_code, 401)

        update = self.api_post("/api/auth/update_tokens", {"refresh": tokens["refresh"]})
        self.assertEqual(update.status_code, 401)

    def test_logout_invalid_refresh(self):
        user = self.create_user("user@example.com")
        tokens = self.login(user)
        resp = self.api_post(self.url, {"refresh": "garbage"}, token=tokens["access"])
        self.assertEqual(resp.status_code, 401)

    def test_logout_pair_mismatch(self):
        user1 = self.create_user("u1@example.com")
        user2 = self.create_user("u2@example.com")
        tokens1 = self.login(user1)
        tokens2 = self.login(user2)
        resp = self.api_post(self.url, {"refresh": tokens2["refresh"]}, token=tokens1["access"])
        self.assertEqual(resp.status_code, 400)

    def test_logout_missing_refresh(self):
        user = self.create_user("user@example.com")
        tokens = self.login(user)
        resp = self.api_post(self.url, {}, token=tokens["access"])
        self.assertEqual(resp.status_code, 422)


class RecoveryPasswordTests(BaseAPITestCase):
    url = "/api/auth/recovery_pass"

    @patch(SEND_DELAY)
    @patch(GENERATE_PASSWORD, return_value="NewPass!234")
    def test_recovery_success(self, gen_mock, send_mock):
        self.create_user("user@example.com")
        resp = self.api_post(self.url, {"email": "user@example.com"})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.json()["success"])
        self.assertEqual(resp.json()["message"], "Password sent")
        gen_mock.assert_called_once()
        send_mock.assert_called_once()
        args = send_mock.call_args.args
        self.assertIn("NewPass!234", args[1])
        self.assertEqual(args[2], "user@example.com")

        login = self.api_post("/api/auth/authorization", {"email": "user@example.com", "password": "NewPass!234"})
        self.assertEqual(login.status_code, 200)

    def test_recovery_unknown_email(self):
        resp = self.api_post(self.url, {"email": "ghost@example.com"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("does not exist", resp.json()["error"])

    def test_recovery_validation(self):
        self.assertEqual(self.api_post(self.url, {"email": "invalid"}).status_code, 422)
        self.assertEqual(self.api_post(self.url, {}).status_code, 422)


class MeTests(BaseAPITestCase):
    url = "/api/auth/me/"

    def test_me_requires_auth(self):
        self.assertEqual(self.api_get(self.url).status_code, 401)

    def test_me_invalid_token(self):
        self.assertEqual(self.api_get(self.url, token="invalid").status_code, 401)

    def test_me_regular_user(self):
        user = self.create_user("user@example.com", role="Buyer")
        resp = self.api_get(self.url, user=user)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["id"], user.id)
        self.assertEqual(data["username"], user.username)
        self.assertEqual(data["email"], user.email)
        self.assertIsNone(data["photo"])
        self.assertEqual(data["roles"], ["Buyer"])
        self.assertFalse(data["is_moderator"])
        self.assertFalse(data["is_arbitrator"])

    def test_me_roles_and_flags(self):
        moderator = self.create_user("mod@example.com", role="Moderator")
        data = self.api_get(self.url, user=moderator).json()
        self.assertTrue(data["is_moderator"])
        self.assertFalse(data["is_arbitrator"])

        arbitrator = self.create_user("arb@example.com", role="Arbitrator")
        data = self.api_get(self.url, user=arbitrator).json()
        self.assertFalse(data["is_moderator"])
        self.assertTrue(data["is_arbitrator"])

        admin = self.create_user("admin@example.com", role="Admin")
        self.add_role(admin, "Buyer")
        data = self.api_get(self.url, user=admin).json()
        self.assertTrue(data["is_moderator"])
        self.assertTrue(data["is_arbitrator"])
        self.assertEqual(set(data["roles"]), {"Admin", "Buyer"})

        superuser = self.create_user("root@example.com", is_superuser=True)
        data = self.api_get(self.url, user=superuser).json()
        self.assertTrue(data["is_moderator"])
        self.assertTrue(data["is_arbitrator"])

    def test_me_no_roles(self):
        user = self.create_user("user@example.com")
        data = self.api_get(self.url, user=user).json()
        self.assertEqual(data["roles"], [])
