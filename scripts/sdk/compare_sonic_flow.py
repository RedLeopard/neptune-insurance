"""Compare the published Neptune baseline with the isolated B02 saved draft."""
import json
from copy import deepcopy

import boto3
from botocore.exceptions import ClientError
from discover_flows import find_one


def main():
    client = boto3.client("connect", region_name="us-west-2")
    instances = [i for p in client.get_paginator("list_instances").paginate()
                 for i in p["InstanceSummaryList"]]
    instance = find_one(instances, "InstanceAlias", "neptune-insurance-lab")["Id"]
    flows = [f for p in client.get_paginator("list_contact_flows").paginate(
        InstanceId=instance, ContactFlowTypes=["CONTACT_FLOW"])
        for f in p["ContactFlowSummaryList"]]
    original = find_one(flows, "Name", "Neptune-Inbound-Voice")
    test = find_one(flows, "Name", "Neptune-B02-Sonic-Test")
    baseline = client.describe_contact_flow(
        InstanceId=instance, ContactFlowId=original["Id"])["ContactFlow"]
    draft = client.describe_contact_flow(
        InstanceId=instance, ContactFlowId=test["Arn"] + ":$SAVED"
    )["ContactFlow"]
    if baseline["Status"] != "PUBLISHED" or draft["Status"] != "SAVED":
        raise ValueError("Expected published baseline and saved test draft")
    a, b = (json.loads(x["Content"]) for x in (baseline, draft))
    old = {x["Identifier"]: x for x in a["Actions"]}
    new = {x["Identifier"]: x for x in b["Actions"]}
    print("Published actions:", len(old), "| Draft actions:", len(new))
    print("Added:", sorted(new.keys() - old.keys()))
    print("Removed:", sorted(old.keys() - new.keys()))
    changed = sorted(k for k in old.keys() & new.keys() if old[k] != new[k])
    print("Changed actions:", changed)
    key = "Neptune Agentic CX"
    for label, action in (("Baseline", old[key]), ("Test draft", new[key])):
        speech = {k: v for k, v in action["Parameters"].items()
                  if any(t in k.lower() for t in ("speech", "voice", "model", "engine"))}
        print(label + " speech settings:", json.dumps(speech, indent=2))
    clean_old, clean_new = deepcopy(old), deepcopy(new)
    for graph in (clean_old, clean_new):
        graph[key]["Parameters"].pop("SpeechRecognitionConfiguration", None)
    print("Other action configuration unchanged:", clean_old == clean_new)
    print("Entry action unchanged:", a["StartAction"] == b["StartAction"])
    print("Model identity is not proven by the speech engine setting alone.")
    print("No AWS resources modified.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
