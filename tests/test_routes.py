"""
Account API Service Test Suite

Test cases can be run with the following:
  nosetests -v --with-spec --spec-color
  coverage report -m
"""
import os
import logging
from unittest import TestCase
from urllib.parse import urlsplit
from tests.factories import AccountFactory
from service.common import status  # HTTP Status Codes
from service.models import db, Account, init_db
from service.routes import app

DATABASE_URI = os.getenv(
    "DATABASE_URI", "postgresql://postgres:postgres@localhost:5432/postgres"
)

BASE_URL = "/accounts"


######################################################################
#  T E S T   C A S E S
######################################################################
class TestAccountService(TestCase):
    """Account Service Tests"""

    @classmethod
    def setUpClass(cls):
        """Run once before all tests"""
        app.config["TESTING"] = True
        app.config["DEBUG"] = False
        app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URI
        app.logger.setLevel(logging.CRITICAL)
        init_db(app)

    @classmethod
    def tearDownClass(cls):
        """Runs once before test suite"""

    def setUp(self):
        """Runs before each test"""
        db.session.query(Account).delete()  # clean up the last tests
        db.session.commit()

        self.client = app.test_client()

    def tearDown(self):
        """Runs once after each test case"""
        db.session.remove()

    ######################################################################
    #  H E L P E R   M E T H O D S
    ######################################################################

    def _create_accounts(self, count):
        """Factory method to create accounts in bulk"""
        accounts = []
        for _ in range(count):
            account = AccountFactory()
            response = self.client.post(BASE_URL, json=account.serialize())
            self.assertEqual(
                response.status_code,
                status.HTTP_201_CREATED,
                "Could not create test Account",
            )
            new_account = response.get_json()
            account.id = new_account["id"]
            accounts.append(account)
        return accounts

    ######################################################################
    #  A C C O U N T   T E S T   C A S E S
    ######################################################################

    def test_index(self):
        """It should get 200_OK from the Home Page"""
        response = self.client.get("/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_security_headers(self):
        """It should set Talisman security headers on an HTTPS response."""
        response = self.client.get("/", base_url="https://localhost")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn("default-src", response.headers["Content-Security-Policy"])
        self.assertIn("max-age=", response.headers["Strict-Transport-Security"])

    def test_cors_allows_configured_origin(self):
        """It should allow configured origins to read Accounts responses."""
        origin = app.config["CORS_ALLOWED_ORIGINS"][0]
        response = self.client.get(BASE_URL, headers={"Origin": origin})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], origin)

    def test_cors_preflight(self):
        """It should allow the Accounts API methods and JSON content type."""
        origin = app.config["CORS_ALLOWED_ORIGINS"][0]
        response = self.client.options(f"{BASE_URL}/1", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "Content-Type",
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], origin)
        self.assertIn("PUT", response.headers["Access-Control-Allow-Methods"])
        self.assertIn("Content-Type", response.headers["Access-Control-Allow-Headers"])

    def test_cors_excludes_other_origins_and_routes(self):
        """It should omit CORS headers outside the configured policy."""
        origin = app.config["CORS_ALLOWED_ORIGINS"][0]
        for path, browser_origin in ((BASE_URL, "https://other.example"), ("/health", origin)):
            with self.subTest(path=path, origin=browser_origin):
                response = self.client.get(path, headers={"Origin": browser_origin})
                self.assertNotIn("Access-Control-Allow-Origin", response.headers)

    def test_health(self):
        """It should be healthy"""
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "OK")

    def test_create_account(self):
        """It should Create a new Account"""
        account = AccountFactory()
        response = self.client.post(
            BASE_URL,
            json=account.serialize(),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Make sure location header is set
        location = response.headers.get("Location", None)
        self.assertEqual(urlsplit(location).path, f"{BASE_URL}/{response.get_json()['id']}")

        # Check the data is correct
        new_account = response.get_json()
        self.assertEqual(new_account["name"], account.name)
        self.assertEqual(new_account["email"], account.email)
        self.assertEqual(new_account["address"], account.address)
        self.assertEqual(new_account["phone_number"], account.phone_number)
        self.assertEqual(new_account["date_joined"], str(account.date_joined))

    def test_bad_request(self):
        """It should not Create an Account when sending the wrong data"""
        response = self.client.post(BASE_URL, json={"name": "not enough data"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unsupported_media_type(self):
        """It should not Create an Account when sending the wrong media type"""
        account = AccountFactory()
        response = self.client.post(
            BASE_URL,
            json=account.serialize(),
            content_type="test/html"
        )
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_get_account(self):
        """It should read a customer account by ID."""
        account = self._create_accounts(1)[0]
        response = self.client.get(f"{BASE_URL}/{account.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get_json(), account.serialize())

    def test_get_account_not_found(self):
        """It should return 404 for an account that does not exist."""
        response = self.client.get(f"{BASE_URL}/1")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.get_json()["status"], status.HTTP_404_NOT_FOUND)

    def test_list_accounts(self):
        """It should list all customer accounts."""
        accounts = self._create_accounts(5)
        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertCountEqual(response.get_json(), [account.serialize() for account in accounts])

    def test_list_accounts_empty(self):
        """It should return an empty array when no accounts exist."""
        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get_json(), [])

    def test_update_account(self):
        """It should persist updated details and keep the join date when omitted."""
        account = self._create_accounts(1)[0]
        path = f"{BASE_URL}/{account.id}"
        data = account.serialize()
        del data["date_joined"]
        data["name"] = "Updated Customer"
        data["id"] = account.id + 1
        response = self.client.put(path, json=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected = dict(account.serialize(), name=data["name"])
        self.assertEqual(response.get_json(), expected)
        self.assertEqual(self.client.get(path).get_json(), expected)

    def test_update_account_not_found(self):
        """It should return 404 when the account cannot be updated."""
        response = self.client.put(f"{BASE_URL}/1", json=AccountFactory().serialize())
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_rejects_invalid_account_data(self):
        """It should reject malformed payloads and preserve the stored account."""
        account = self._create_accounts(1)[0]
        path = f"{BASE_URL}/{account.id}"
        for payload in ([], {"name": "Incomplete"}, dict(account.serialize(), date_joined="invalid")):
            with self.subTest(payload=payload):
                response = self.client.put(path, json=payload)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(self.client.get(path).get_json(), account.serialize())

    def test_delete_account(self):
        """It should remove an account and allow a repeat deletion."""
        account = self._create_accounts(1)[0]
        path = f"{BASE_URL}/{account.id}"
        for _ in range(2):
            response = self.client.delete(path)
            self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
            self.assertEqual(response.data, b"")
        self.assertEqual(self.client.get(path).status_code, status.HTTP_404_NOT_FOUND)
