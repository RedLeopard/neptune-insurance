"""Publish the validated isolated B02 flow only; never change phone routing."""
import argparse
import json
import os
import tempfile
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from discover_flows import find_one
from validate_sonic_flow import normalize, validate_graph

TARGET = "Neptune-B02-Sonic-Test"
SOURCE = "Neptune-Inbound-Voice"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="Publish isolated test flow; otherwise read-only preflight")
    args = parser.parse_args()
    client = boto3.client("connect", region_name="us-west-2")
    instances = [i for p in client.get_paginator("list_instances").paginate()
                 for i in p["InstanceSummaryList"]]
    iid = find_one(instances, "InstanceAlias", "neptune-insurance-lab")["Id"]
    flows = [f for p in client.get_paginator("list_contact_flows").paginate(
        InstanceId=iid, ContactFlowTypes=["CONTACT_FLOW"])
        for f in p["ContactFlowSummaryList"]]
    source, target = (find_one(flows, "Name", n) for n in (SOURCE, TARGET))
    if source["Id"] == target["Id"]:
        raise ValueError("Source and target must be different")

    def describe(flow_id):
        return client.describe_contact_flow(InstanceId=iid,
                                           ContactFlowId=flow_id)["ContactFlow"]

    live = describe(source["Id"])
    draft = describe(target["Arn"] + ":$SAVED")
    if live["Name"] != SOURCE or draft["Name"] != TARGET or live["Status"] != "PUBLISHED":
        raise ValueError("Unexpected source or target")
    baseline, candidate = (json.loads(f["Content"]) for f in (live, draft))
    old_start, old, old_engine = normalize(baseline)
    new_start, new, new_engine = normalize(candidate)
    if (old_engine, new_engine) != ("AMAZON_AGENTIC_VOICE", "AMAZON_SPEECH_TO_SPEECH"):
        raise ValueError("Unexpected engines")
    if old_start != new_start or old != new:
        raise ValueError("Unexpected runtime difference")
    print("PASS: Preflight;", validate_graph(new_start, new), "reachable actions")
    if not args.apply:
        print("Read-only preview. Use --apply to publish only", TARGET)
        return

    os.umask(0o077)
    root = Path.home() / "Neptune-Private-Backups" / "B02"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix="publish-", dir=root))
    for name, data in (("baseline.json", baseline), ("test-draft.json", candidate)):
        (folder / name).write_text(json.dumps(data, indent=2), encoding="utf-8")

    candidate.setdefault("Metadata", {}).update(name=TARGET, status="PUBLISHED")
    candidate["Metadata"].pop("hash", None)
    # Same flow-language publication pattern used in the Day 13 lab.
    if describe(source["Id"])["Content"] != live["Content"]:
        raise ValueError("Baseline changed during preflight")
    if describe(target["Arn"] + ":$SAVED")["Content"] != draft["Content"]:
        raise ValueError("Draft changed during preflight")
    client.update_contact_flow_content(InstanceId=iid, ContactFlowId=target["Id"],
                                       Content=json.dumps(candidate))
    actual = describe(target["Id"])
    published = json.loads(actual["Content"])
    (folder / "test-after.json").write_text(json.dumps(published, indent=2), encoding="utf-8")
    if actual["Status"] != "PUBLISHED" or actual["Name"] != TARGET:
        raise ValueError("Publication not confirmed; inspect target in console")
    if normalize(published) != (new_start, new, new_engine):
        raise ValueError("Published graph differs from candidate")
    if describe(source["Id"])["Content"] != live["Content"]:
        raise ValueError("Baseline changed during execution; inspect before continuing")
    print("PASS: Published", TARGET)
    print("PASS: Published speech-to-speech graph verified")
    print("PASS: Original inbound flow unchanged")
    print("Private backups:", folder)
    print("No phone number reassigned. Live audio and model identity still unverified.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError, OSError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
