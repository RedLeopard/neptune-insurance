"""SMS/SES website-link sender: extracted handler with portable configuration.

The deployed handler uses the lab's existing approved originator, verified sender
and branded template. Supply those values through configuration in this example.
"""
import html
import logging
import os
import re
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
config = Config(connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 1})
sms = boto3.client("pinpoint-sms-voice-v2", region_name="us-west-2", config=config)
ses = boto3.client("sesv2", region_name="us-west-2", config=config)
WEBSITE = os.environ["WEBSITE_URL"]
SMS_ID = os.environ["SMS_ORIGINATION_ID"]
EMAIL_FROM = os.environ["EMAIL_FROM"]
SMS_MESSAGE = "Neptune Insurance: Your requested website link: " + WEBSITE + " Reply STOP to opt out."
EMAIL_HTML = '<p>Your requested Neptune Insurance website link:</p><a href="' + html.escape(WEBSITE, quote=True) + '">Visit Neptune Insurance</a>'

def normalize_us_phone(value):
    raw = str(value or "").strip()
    if not re.fullmatch(r"[+0-9(). -]+", raw):
        return ""
    digits = "".join(char for char in raw if char in "0123456789")
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return ""

def lambda_handler(event, context):
    params = event.get("Details", {}).get("Parameters", event)
    channel = str(params.get("channel", "")).strip().lower()
    consent = str(params.get("consent", "")).strip().lower()
    if channel == "decline":
        return {"resultCode": "SKIPPED", "channel": channel, "messageId": ""}
    if consent != "true":
        return {"resultCode": "CONSENT_REQUIRED", "channel": channel, "messageId": ""}
    try:
        if channel == "sms":
            phone = normalize_us_phone(params.get("phone", ""))
            if not phone:
                return {"resultCode": "INVALID_PHONE", "channel": channel, "messageId": ""}
            response = sms.send_text_message(
                DestinationPhoneNumber=phone,
                OriginationIdentity=SMS_ID,
                MessageBody=SMS_MESSAGE,
                MessageType="TRANSACTIONAL"
            )
        elif channel == "email":
            email = str(params.get("email", "")).strip()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+[.][^@\s]+", email):
                return {"resultCode": "INVALID_EMAIL", "channel": channel, "messageId": ""}
            response = ses.send_email(
                FromEmailAddress=EMAIL_FROM,
                Destination={"ToAddresses": [email]},
                Content={"Simple": {
                    "Subject": {"Data": "Neptune Insurance | Your Website Link"},
                    "Body": {
                        "Text": {"Data": "As requested, visit Neptune Insurance: " + WEBSITE},
                        "Html": {"Data": EMAIL_HTML}
                    }
                }}
            )
        else:
            return {"resultCode": "INVALID_CHANNEL", "channel": channel, "messageId": ""}
        message_id = str(response.get("MessageId", ""))
        if not message_id:
            return {"resultCode": "UNKNOWN", "channel": channel, "messageId": ""}
        logger.info("Website link accepted: channel=%s messageId=%s", channel, message_id)
        return {"resultCode": "ACCEPTED", "channel": channel, "messageId": message_id}
    except ClientError as error:
        code = str(error.response.get("Error", {}).get("Code", "ClientError"))
        logger.error("Notification error: channel=%s code=%s", channel, code)
        return {"resultCode": "FAILED", "channel": channel, "messageId": "", "errorCode": code}
    except BotoCoreError:
        logger.error("Notification delivery outcome uncertain: channel=%s", channel)
        return {"resultCode": "UNKNOWN", "channel": channel, "messageId": ""}
