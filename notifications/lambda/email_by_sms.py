"""Connect request starter and Lex text-only email fulfillment hook."""
import hashlib
import json
import logging
import os
import re
import time

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)
config = Config(connect_timeout=2, read_timeout=5, retries={"total_max_attempts": 1})
connect = boto3.client("connect", region_name="us-west-2", config=config)
lam = boto3.client("lambda", region_name="us-west-2", config=config)
table = boto3.resource("dynamodb", region_name="us-west-2", config=config).Table(os.environ["REQUEST_TABLE"])
EMAIL = re.compile(r"^[^\s@<>]+@[^\s@<>]+[.][^\s@<>]+$")


def phone(value):
    raw = str(value or "").strip()
    if not re.fullmatch(r"[+0-9(). -]+", raw):
        return ""
    digits = re.sub(r"[^0-9]", "", raw)
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return ""


def output(code, contact_id=""):
    return {"resultCode": code, "smsContactId": contact_id}


def get_request(request_id):
    return table.get_item(Key={"pk": request_id}, ConsistentRead=True).get("Item")


def begin(event):
    details = event.get("Details", {})
    params = details.get("Parameters", {})
    if str(params.get("consent", "")).strip().lower() != "true":
        return output("CONSENT_REQUIRED")
    number = phone(params.get("phone"))
    if not number:
        return output("INVALID_PHONE")
    request_id = str(details.get("ContactData", {}).get("ContactId", ""))
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", request_id):
        return output("INVALID_REQUEST")
    now = int(time.time())
    record = {"pk": request_id, "phone": number, "status": "STARTING", "expiresAt": now + 900}
    try:
        table.put_item(Item=record, ConditionExpression="attribute_not_exists(pk)")
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise
        record = get_request(request_id)
        if not record or record.get("phone") != number or int(record.get("expiresAt", 0)) <= now:
            return output("INVALID_REQUEST")
        if record.get("smsContactId"):
            return output("EMAIL_REQUESTED", record["smsContactId"])
        if record.get("status") != "STARTING":
            return output("UNKNOWN")
    try:
        result = connect.start_outbound_chat_contact(
            InstanceId=os.environ["INSTANCE_ID"],
            ContactFlowId=os.environ["COLLECTOR_FLOW_ID"],
            SourceEndpoint={"Type": "CONNECT_PHONENUMBER_ARN", "Address": os.environ["CONNECT_PHONE_ARN"]},
            DestinationEndpoint={"Type": "TELEPHONE_NUMBER", "Address": number},
            SegmentAttributes={"connect:Subtype": {"ValueString": "connect:SMS"}},
            SupportedMessagingContentTypes=["text/plain"],
            Attributes={"neptuneEmailRequestId": request_id},
            RelatedContactId=request_id,
            ChatDurationInMinutes=60,
            ClientToken=hashlib.sha256(("neptune-email-" + request_id).encode()).hexdigest(),
        )
        contact_id = result.get("ContactId", "")
        if not contact_id:
            return output("UNKNOWN")
        table.update_item(
            Key={"pk": request_id},
            UpdateExpression="SET smsContactId = :contact, #s = :waiting",
            ConditionExpression="#s = :starting",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":contact": contact_id, ":waiting": "WAITING", ":starting": "STARTING"},
        )
        logger.info("Email SMS request started")
        return output("EMAIL_REQUESTED", contact_id)
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "ClientError")
        logger.error("SMS request start error: %s", code)
        return output("FAILED" if code in {"AccessDeniedException", "InvalidRequestException", "ResourceNotFoundException", "ConflictException"} else "UNKNOWN")
    except BotoCoreError:
        logger.error("SMS request start outcome uncertain")
        return output("UNKNOWN")


def reply(event, text, state="Fulfilled", retry=False, attributes=None):
    attrs = dict(attributes or event.get("sessionState", {}).get("sessionAttributes") or {})
    if retry:
        return {"sessionState": {"sessionAttributes": attrs, "dialogAction": {"type": "ElicitIntent"}},
                "messages": [{"contentType": "PlainText", "content": text}]}
    else:
        intent = dict(event.get("sessionState", {}).get("intent") or {"name": "CollectEmail"})
        intent["state"] = state
        action = {"type": "Close"}
    return {"sessionState": {"sessionAttributes": attrs, "intent": intent, "dialogAction": action},
            "messages": [{"contentType": "PlainText", "content": text}]}


def terminal_reply(event, status):
    if status == "SUBMITTED":
        return reply(event, "Your Neptune website email was submitted for delivery. Please check your inbox and spam folder.")
    return reply(event, "I couldn't confirm the email delivery status. Please check your inbox before requesting it again.", state="Failed")


def fulfill(event):
    attrs = dict(event.get("sessionState", {}).get("sessionAttributes") or {})
    request_id = attrs.get("neptuneEmailRequestId", "")
    number = phone(attrs.get("neptuneCustomerPhone"))
    if not request_id or not number:
        return reply(event, "There is no active email request for this text conversation.", state="Failed")
    record = get_request(request_id)
    if not record or record.get("phone") != number or int(record.get("expiresAt", 0)) <= int(time.time()):
        return reply(event, "This email request has expired. Please request a new one when you contact Neptune.", state="Failed")
    status = record.get("status")
    if status not in {"STARTING", "WAITING"}:
        return terminal_reply(event, status)
    # Use the actual text, rather than a speech/NLU-rewritten slot value.
    email = str(event.get("inputTranscript", "")).strip()
    if email.lower() in {"cancel", "skip"}:
        table.update_item(Key={"pk": request_id}, UpdateExpression="SET #s = :cancelled",
                          ConditionExpression="#s IN (:starting, :waiting)", ExpressionAttributeNames={"#s": "status"},
                          ExpressionAttributeValues={":cancelled": "CANCELLED", ":starting": "STARTING", ":waiting": "WAITING"})
        return reply(event, "Email request cancelled. No email was sent.")
    if len(email) > 254 or not EMAIL.fullmatch(email):
        try:
            attempts = int(attrs.get("neptuneEmailAttempts", "0")) + 1
        except ValueError:
            attempts = 1
        attrs["neptuneEmailAttempts"] = str(attempts)
        if attempts >= 3:
            return reply(event, "I couldn't confirm a complete email address. Please request a new email link when you contact Neptune.", state="Failed", attributes=attrs)
        return reply(event, "Please reply with only your complete email address, including @ and the domain. For example: name@example.com", retry=True, attributes=attrs)
    try:
        table.update_item(
            Key={"pk": request_id}, UpdateExpression="SET #s = :processing, emailHash = :hash",
            ConditionExpression="#s IN (:starting, :waiting) AND expiresAt > :now",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":processing": "PROCESSING", ":starting": "STARTING", ":waiting": "WAITING",
                                       ":now": int(time.time()), ":hash": hashlib.sha256(email.encode()).hexdigest()},
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return terminal_reply(event, (get_request(request_id) or {}).get("status"))
        raise
    try:
        response = lam.invoke(
            FunctionName=os.environ["NOTIFICATION_FUNCTION_ARN"], InvocationType="RequestResponse",
            Payload=json.dumps({"Details": {"Parameters": {"channel": "email", "email": email, "phone": "", "consent": "true"}}}).encode(),
        )
        result = json.loads(response["Payload"].read()) if not response.get("FunctionError") else {}
        code = result.get("resultCode", "UNKNOWN")
        status = "SUBMITTED" if code == "ACCEPTED" else "UNKNOWN" if code == "UNKNOWN" else "FAILED"
        table.update_item(Key={"pk": request_id}, UpdateExpression="SET #s = :s, messageId = :message",
                          ExpressionAttributeNames={"#s": "status"},
                          ExpressionAttributeValues={":s": status, ":message": str(result.get("messageId", ""))})
        logger.info("Email reply processed: %s", status)
        if status == "FAILED":
            return reply(event, "I couldn't send the email. Please request help from Neptune.", state="Failed")
        return terminal_reply(event, status)
    except (BotoCoreError, ClientError, ValueError, KeyError):
        logger.error("Email reply outcome uncertain; automatic resend suppressed")
        return terminal_reply(event, "UNKNOWN")


def lambda_handler(event, context):
    try:
        if event.get("sessionState") is not None and "inputTranscript" in event:
            return fulfill(event)
        return begin(event)
    except (BotoCoreError, ClientError):
        logger.error("Email-by-SMS backend unavailable")
        if event.get("sessionState") is not None:
            return terminal_reply(event, "UNKNOWN")
        return output("UNKNOWN")
