"""B02: read-only Connect discovery, private backup and speech inspection."""
import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def find_one(items, field, name):
    matches = [item for item in items if item.get(field) == name]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name!r}; found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", default="us-west-2")
    parser.add_argument("--instance", default="neptune-insurance-lab")
    parser.add_argument("--flow", default="Neptune-Inbound-Voice")
    parser.add_argument("--profile", help="Optional existing AWS CLI profile")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    connect = session.client("connect")

    instances = [
        item
        for page in connect.get_paginator("list_instances").paginate()
        for item in page["InstanceSummaryList"]
    ]
    instance = find_one(instances, "InstanceAlias", args.instance)
    print("PASS: Neptune instance found")

    flows = [
        item
        for page in connect.get_paginator("list_contact_flows").paginate(
            InstanceId=instance["Id"], ContactFlowTypes=["CONTACT_FLOW"]
        )
        for item in page["ContactFlowSummaryList"]
    ]
    flow = find_one(flows, "Name", args.flow)

    response = connect.describe_contact_flow(
        InstanceId=instance["Id"], ContactFlowId=flow["Id"]
    )["ContactFlow"]
    if response.get("Status") != "PUBLISHED":
        raise ValueError("Expected a published contact flow")
    content = json.loads(response["Content"])

    folder = Path.home() / "Neptune-Private-Backups" / "B02"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    fd, filename = tempfile.mkstemp(
        prefix=f"{args.flow}-{stamp}-", suffix=".json", dir=folder
    )
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(content, handle, indent=2)
        handle.write("\n")

    print("PASS: Published voice flow retrieved")
    print("PASS: Private backup saved outside repository:", filename)
    print("Total actions:", len(content["Actions"]))

    action = find_one(content["Actions"], "Identifier", "Neptune Agentic CX")
    speech = action["Parameters"].get("SpeechRecognitionConfiguration", {})
    print("Agentic CX block type:", action["Type"])
    print("Speech configuration:", json.dumps(speech, indent=2))
    print("Engine settings alone do not prove the underlying model version.")
    print("No AWS resources modified.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (BotoCoreError, ValueError, OSError) as exc:
        print("Discovery stopped:", type(exc).__name__)
        raise SystemExit(1)
