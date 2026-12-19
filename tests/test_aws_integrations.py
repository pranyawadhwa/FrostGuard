import base64
import os
import unittest
from unittest.mock import patch

from backend.notifications.polly_service import synthesize_advisory
from backend.notifications.sns_service import publish_frost_sms
from backend.storage import repository


class Stream:
    def read(self):
        return b"real-mp3-bytes"


class PollyClient:
    def synthesize_speech(self, **kwargs):
        self.kwargs = kwargs
        return {"AudioStream": Stream()}


class SnsClient:
    def publish(self, **kwargs):
        self.kwargs = kwargs
        return {"MessageId": "aws-message-id"}


class FakeTable:
    def __init__(self):
        self.items = {}
    def put_item(self, Item):
        self.items[(Item["kind"], Item["id"])] = Item
    def get_item(self, Key):
        item = self.items.get((Key["kind"], Key["id"]))
        return {"Item": item} if item else {}


class FakeDynamoResource:
    def __init__(self):
        self.table = FakeTable()
    def Table(self, name):
        return self.table


class AwsIntegrationTests(unittest.TestCase):
    def setUp(self):
        repository._records.clear()
        self.old_store = repository.store
        repository.store = repository.MemoryStore()

    def tearDown(self):
        repository.store = self.old_store

    def test_farmer_assessment_alert_and_feedback_storage(self):
        farmer = {"id": "f1", "name": "A", "created_at": "2026-01-01T00:00:00Z"}
        repository.create_farmer(farmer)
        self.assertEqual(repository.get_farmer("f1")["name"], "A")
        self.assertEqual(repository.list_farmers(), [farmer])
        repository.save_assessment({"id": "a1", "created_at": "2026-01-01T00:00:00Z"})
        repository.store.put("alert", {"id": "alert1", "created_at": "2026-01-01T00:00:00Z"})
        repository.save_feedback({"id": "fb1", "created_at": "2026-01-01T00:00:00Z"})
        self.assertEqual(repository.get_alerts()[0]["id"], "alert1")
        self.assertEqual(repository.store.get("feedback", "fb1")["id"], "fb1")

    def test_dynamo_storage_with_mocked_client(self):
        resource = FakeDynamoResource()
        store = repository.DynamoStore("test-table", resource)
        store.put("farmer", {"id": "d1", "name": "D", "created_at": "2026-01-01T00:00:00Z"})
        self.assertEqual(store.get("farmer", "d1")["name"], "D")

    @patch.dict(os.environ, {"FROSTGUARD_AWS_MODE": "aws"})
    def test_polly_english_and_hindi_generate_encoded_audio(self):
        for language, code in (("en", "en-IN"), ("hi", "hi-IN")):
            client = PollyClient()
            result = synthesize_advisory("test", language, client)
            self.assertEqual(result["status"], "generated")
            self.assertEqual(result["mime_type"], "audio/mpeg")
            self.assertEqual(base64.b64decode(result["audio_base64"]), b"real-mp3-bytes")
            self.assertEqual(client.kwargs["LanguageCode"], code)

    def test_polly_punjabi_is_truthfully_unsupported(self):
        result = synthesize_advisory("ਪਰੀਖਿਆ", "pa", PollyClient())
        self.assertEqual(result["status"], "unsupported_language")
        self.assertIsNone(result["audio_base64"])

    @patch.dict(os.environ, {"FROSTGUARD_AWS_MODE": "aws", "FROSTGUARD_SMS_ENABLED": "true"})
    def test_sns_publish_and_failures(self):
        result = publish_frost_sms("+919876543210", "warning", SnsClient())
        self.assertEqual(result["status"], "accepted_by_sns")
        self.assertEqual(result["delivery"], "unknown")
        self.assertEqual(publish_frost_sms("bad", "warning")["status"], "invalid_phone")
        class FailingSns:
            def publish(self, **kwargs):
                raise RuntimeError("configuration failure")
        self.assertEqual(publish_frost_sms("+919876543210", "warning", FailingSns())["status"], "failed")

    @patch.dict(os.environ, {"FROSTGUARD_AWS_MODE": "aws", "FROSTGUARD_SMS_ENABLED": "true"})
    def test_sns_permission_failure(self):
        from botocore.exceptions import ClientError
        class DeniedSns:
            def publish(self, **kwargs):
                raise ClientError({"Error": {"Code": "AccessDenied", "Message": "no"}}, "Publish")
        self.assertEqual(publish_frost_sms("+919876543210", "warning", DeniedSns())["status"], "permission_denied")

    @patch.dict(os.environ, {"FROSTGUARD_AWS_MODE": "local", "FROSTGUARD_SMS_ENABLED": "true"})
    def test_local_mode_does_not_claim_aws(self):
        self.assertEqual(synthesize_advisory("test", "en")["status"], "local_mode")
        self.assertEqual(publish_frost_sms("+919876543210", "test")["status"], "local_mode")

    @patch.dict(os.environ, {"FROSTGUARD_SMS_ENABLED": "false"}, clear=False)
    def test_sns_disabled(self):
        self.assertEqual(publish_frost_sms("+919876543210", "test")["status"], "disabled")
