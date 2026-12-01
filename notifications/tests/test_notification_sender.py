import importlib.util
import os
from pathlib import Path
import unittest
from botocore.exceptions import ClientError, ReadTimeoutError

os.environ.update(
    AWS_ACCESS_KEY_ID="testing", AWS_SECRET_ACCESS_KEY="testing",
    AWS_EC2_METADATA_DISABLED="true", AWS_DEFAULT_REGION="us-west-2",
    WEBSITE_URL="https://example.test/neptune",
    SMS_ORIGINATION_ID="example-originator", EMAIL_FROM="neptune@example.test",
)
path = Path(__file__).parent.parent / "lambda/notification_sender.py"
spec = importlib.util.spec_from_file_location("notification_sender", path)
sender = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sender)


class Provider:
    def __init__(self):
        self.calls = []
        self.error = None
        self.result = {"MessageId": "example-message"}

    def send_text_message(self, **parameters):
        self.calls.append(parameters)
        if self.error:
            raise self.error
        return self.result

    send_email = send_text_message


class SenderTests(unittest.TestCase):
    def setUp(self):
        sender.sms = Provider()
        sender.ses = Provider()

    def call(self, **parameters):
        return sender.lambda_handler({"Details": {"Parameters": parameters}}, None)

    def test_consent_and_decline_do_not_send(self):
        self.assertEqual(self.call(channel="sms", consent="false", phone="2125550123")["resultCode"], "CONSENT_REQUIRED")
        self.assertEqual(self.call(channel="decline")["resultCode"], "SKIPPED")
        self.assertEqual(sender.sms.calls, [])

    def test_normalized_us_number_and_message(self):
        self.assertEqual(self.call(channel="sms", consent=True, phone="(212) 555-0123")["resultCode"], "ACCEPTED")
        self.assertEqual(sender.sms.calls[0]["DestinationPhoneNumber"], "+12125550123")
        self.assertIn("https://example.test/neptune", sender.sms.calls[0]["MessageBody"])

    def test_invalid_input_does_not_reach_provider(self):
        self.assertEqual(self.call(channel="sms", consent="true", phone="one billion")["resultCode"], "INVALID_PHONE")
        self.assertEqual(self.call(channel="email", consent="true", email="missing-at.example.test")["resultCode"], "INVALID_EMAIL")
        self.assertEqual(sender.sms.calls + sender.ses.calls, [])

    def test_exact_email_destination(self):
        self.assertEqual(self.call(channel="email", consent="true", email="customer@example.test")["resultCode"], "ACCEPTED")
        self.assertEqual(sender.ses.calls[0]["Destination"], {"ToAddresses": ["customer@example.test"]})

    def test_provider_rejection_is_failure(self):
        sender.sms.error = ClientError({"Error": {"Code": "AccessDeniedException"}}, "SendTextMessage")
        self.assertEqual(self.call(channel="sms", consent=True, phone="2125550123")["resultCode"], "FAILED")

    def test_transport_timeout_is_uncertain(self):
        sender.sms.error = ReadTimeoutError(endpoint_url="https://example.test")
        self.assertEqual(self.call(channel="sms", consent=True, phone="2125550123")["resultCode"], "UNKNOWN")

    def test_missing_provider_message_id_is_uncertain(self):
        sender.sms.result = {}
        self.assertEqual(self.call(channel="sms", consent=True, phone="2125550123")["resultCode"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
