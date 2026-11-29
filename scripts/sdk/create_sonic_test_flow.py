"""Create one isolated, unpublished B02 flow using the current Connect baseline."""
import json
import boto3
from botocore.exceptions import ClientError
from discover_flows import find_one

REGION = "us-west-2"
INSTANCE = "neptune-insurance-lab"
SOURCE = "Neptune-Inbound-Voice"
TARGET = "Neptune-B02-Sonic-Test"

def main():
    client = boto3.client("connect", region_name=REGION)
    instances = [i for p in client.get_paginator("list_instances").paginate()
                 for i in p["InstanceSummaryList"]]
    instance = find_one(instances, "InstanceAlias", INSTANCE)["Id"]
    flows = [f for p in client.get_paginator("list_contact_flows").paginate(
        InstanceId=instance, ContactFlowTypes=["CONTACT_FLOW"])
        for f in p["ContactFlowSummaryList"]]
    if any(f["Name"] == TARGET for f in flows):
        print("STOP: Test flow already exists; no resources changed.")
        return
    original = find_one(flows, "Name", SOURCE)
    source = client.describe_contact_flow(
        InstanceId=instance, ContactFlowId=original["Id"])["ContactFlow"]
    if source["Status"] != "PUBLISHED":
        raise ValueError("Source must be published")
    graph = json.loads(source["Content"])
    action = find_one(graph["Actions"], "Identifier", "Neptune Agentic CX")
    if action["Parameters"]["SpeechRecognitionConfiguration"]["SpeechRecognitionEngine"] != "AMAZON_AGENTIC_VOICE":
        raise ValueError("Unexpected source speech engine; inspect before proceeding")
    metadata = graph.get("Metadata", {})
    metadata.update(name=TARGET, description="Isolated B02 speech-to-speech experiment", status="SAVED")
    metadata.pop("hash", None)
    result = client.create_contact_flow(
        InstanceId=instance, Name=TARGET, Type="CONTACT_FLOW",
        Description="Isolated B02 speech-to-speech experiment; do not associate public number",
        Content=json.dumps(graph), Status="SAVED")
    saved = client.describe_contact_flow(
        InstanceId=instance, ContactFlowId=result["ContactFlowArn"] + ":$SAVED")["ContactFlow"]
    copy = json.loads(saved["Content"])
    if saved["Status"] != "SAVED" or copy["Actions"] != graph["Actions"]:
        raise ValueError("Draft read-back differs; inspect test flow before proceeding")
    after = client.describe_contact_flow(
        InstanceId=instance, ContactFlowId=original["Id"])["ContactFlow"]
    if after["Content"] != source["Content"]:
        raise ValueError("Source changed concurrently; stop and review")
    print("PASS: Created", TARGET)
    print("PASS: Draft saved, all", len(copy["Actions"]), "actions preserved")
    print("PASS: Published source unchanged")
    print("No number reassigned; test flow remains unpublished.")
    print("Speech engine unchanged; next inspect supported S2S setting.")

if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
