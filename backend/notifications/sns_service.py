"""SNS SMS publishing with deliberately conservative delivery wording."""
import os
import re

E164 = re.compile(r"^\+[1-9]\d{7,14}$")


def publish_frost_sms(phone, message, client=None):
    if not E164.fullmatch(phone or ""):
        return {"status": "invalid_phone", "message_id": None, "delivery": "not_attempted", "detail": "Use E.164, for example +919876543210."}
    if os.getenv("FROSTGUARD_SMS_ENABLED", "false").lower() != "true":
        return {"status": "disabled", "message_id": None, "delivery": "not_attempted", "detail": "SMS is disabled by configuration."}
    if os.getenv("FROSTGUARD_AWS_MODE", "local").lower() != "aws":
        return {"status": "local_mode", "message_id": None, "delivery": "not_attempted", "detail": "Local demo mode does not call SNS or simulate delivery."}
    try:
        if client is None:
            import boto3
            client = boto3.client("sns", region_name=os.getenv("AWS_REGION"))
        response = client.publish(PhoneNumber=phone, Message=message)
        return {"status": "accepted_by_sns", "message_id": response.get("MessageId"), "delivery": "unknown",
                "detail": "SNS accepted the request; handset delivery is not confirmed."}
    except Exception as exc:
        name = exc.__class__.__name__
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        status = "permission_denied" if code in {"AccessDenied", "AuthorizationError", "UnauthorizedOperation"} else "failed"
        return {"status": status, "message_id": None, "delivery": "not_confirmed", "detail": f"SNS publish failed: {name}"}
