"""Preserve the existing SMS route using the imported Connect phone ARN."""


def flow_id(value):
    return value.rsplit("/", 1)[-1]


def ensure_sms_association(client, instance_id, connect_phone_arn, default_flow_id):
    if ":connect:" not in connect_phone_arn or ":phone-number/" not in connect_phone_arn:
        raise ValueError("Use the imported Connect phone-number ARN.")
    parameters = {
        "InstanceId": instance_id,
        "ResourceId": connect_phone_arn,
        "ResourceType": "SMS_PHONE_NUMBER",
    }
    try:
        existing = client.get_flow_association(**parameters)
    except client.exceptions.ResourceNotFoundException:
        existing = None
    if existing is None:
        client.associate_flow(**parameters, FlowId=default_flow_id)
    confirmed = client.get_flow_association(**parameters)
    expected = existing["FlowId"] if existing else default_flow_id
    if flow_id(confirmed["FlowId"]) != flow_id(expected):
        raise RuntimeError("SMS association changed during verification.")
    return confirmed
