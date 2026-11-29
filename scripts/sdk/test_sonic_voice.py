"""Place one consented live test call into the published B02 flow."""
import json
import re
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from discover_flows import find_one
from validate_sonic_flow import normalize, validate_graph


def main():
    client = boto3.client("connect", region_name="us-west-2",
                          config=Config(retries={"total_max_attempts": 1}))
    instances = [i for p in client.get_paginator("list_instances").paginate()
                 for i in p["InstanceSummaryList"]]
    iid = find_one(instances, "InstanceAlias", "neptune-insurance-lab")["Id"]
    flows = [f for p in client.get_paginator("list_contact_flows").paginate(
        InstanceId=iid, ContactFlowTypes=["CONTACT_FLOW"])
        for f in p["ContactFlowSummaryList"]]
    target = find_one(flows, "Name", "Neptune-B02-Sonic-Test")
    published = client.describe_contact_flow(
        InstanceId=iid, ContactFlowId=target["Id"])["ContactFlow"]
    if published["Status"] != "PUBLISHED" or published["Name"] != target["Name"]:
        raise ValueError("Test flow must be published")
    start, actions, engine = normalize(json.loads(published["Content"]))
    if engine != "AMAZON_SPEECH_TO_SPEECH":
        raise ValueError("Test flow does not use speech-to-speech")
    print("PASS:", validate_graph(start, actions), "reachable actions; speech-to-speech enabled")
    source = input("Existing Connect caller ID (+1...): ").strip()
    destination = input("Your own US phone number (+1...): ").strip()
    if not all(re.fullmatch(r"\+1[2-9][0-9]{9}", n) for n in (source, destination)):
        raise ValueError("Use US E.164 phone numbers")
    if source == destination:
        raise ValueError("Source and destination must differ")
    print("One outbound test call; normal AWS usage charges may apply.")
    if input("Type CALL to confirm you own/control the destination: ").strip() != "CALL":
        print("Cancelled. No call placed.")
        return
    result = client.start_outbound_voice_contact(
        InstanceId=iid, ContactFlowId=target["Id"],
        SourcePhoneNumber=source, DestinationPhoneNumber=destination,
        ClientToken=str(uuid.uuid4()), RingTimeoutInSeconds=30,
        Attributes={"labTest": "B02-S2S"}, TrafficType="GENERAL")
    print("PASS: AWS accepted test call request")
    print("Contact ID (keep locally):", result["ContactId"])
    print("Answer your phone and press 3 for Auto Claims.")
    print("No inbound phone routing modified. Call success requires live observation.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
