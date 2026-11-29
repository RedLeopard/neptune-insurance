"""Promote or revert the tested speech engine on the existing public voice flow.

Default is read-only. Use --apply for promotion, --rollback --apply to revert.
Never changes phone number associations. Do not edit flows concurrently.
"""
import argparse
import json
import os
import tempfile
from copy import deepcopy
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from discover_flows import find_one
from validate_sonic_flow import normalize, validate_graph

LIVE = "Neptune-Inbound-Voice"
TEST = "Neptune-B02-Sonic-Test"
AGENT = "Neptune Agentic CX"
OLD = "AMAZON_AGENTIC_VOICE"
NEW = "AMAZON_SPEECH_TO_SPEECH"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    client = boto3.client("connect", region_name="us-west-2")
    instances = [i for p in client.get_paginator("list_instances").paginate()
                 for i in p["InstanceSummaryList"]]
    iid = find_one(instances, "InstanceAlias", "neptune-insurance-lab")["Id"]
    flows = [f for p in client.get_paginator("list_contact_flows").paginate(
        InstanceId=iid, ContactFlowTypes=["CONTACT_FLOW"])
        for f in p["ContactFlowSummaryList"]]
    live, test = (find_one(flows, "Name", n) for n in (LIVE, TEST))
    if live["Id"] == test["Id"]:
        raise ValueError("Live and test must be distinct")

    def describe(flow_id):
        return client.describe_contact_flow(
            InstanceId=iid, ContactFlowId=flow_id)["ContactFlow"]

    def saved():
        try:
            return json.loads(describe(live["Arn"] + ":$SAVED")["Content"])
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ResourceNotFoundException":
                return None
            raise

    before, tested = describe(live["Id"]), describe(test["Id"])
    if any(f["Status"] != "PUBLISHED" or f["Name"] != n
           for f, n in ((before, LIVE), (tested, TEST))):
        raise ValueError("Both named flows must be published")
    baseline, reference = (json.loads(f["Content"]) for f in (before, tested))
    start, actions, engine = normalize(baseline)
    ts, ta, te = normalize(reference)
    if te != NEW or (start, actions) != (ts, ta):
        raise ValueError("Live and tested runtime graphs differ unexpectedly")
    if engine not in (OLD, NEW):
        raise ValueError("Unexpected live engine")
    desired = OLD if args.rollback else NEW
    print("PASS: Tested graph matches live;", validate_graph(start, actions),
          "reachable actions")
    print("Live engine:", engine, "->", desired)
    if engine == desired:
        print("Already configured; no write required.")
        return
    draft = saved()
    if draft is not None:
        # Saved editor metadata and generated language IDs can differ from live.
        # Preserve the saved editor state, but never publish unrelated runtime edits.
        ds, da, de = normalize(draft)
        extras = lambda g: {k: v for k, v in g.items()
                            if k not in ("Metadata", "Actions", "StartAction")}
        if (ds, da, de) != (start, actions, engine) or extras(draft) != extras(baseline):
            print("Draft engine:", de)
            print("Draft entry matches:", ds == start)
            print("Draft added actions:", sorted(da.keys() - actions.keys()))
            print("Draft removed actions:", sorted(actions.keys() - da.keys()))
            print("Draft changed actions:", sorted(k for k in da.keys() & actions.keys()
                                                  if da[k] != actions[k]))
            raise ValueError("Unpublished runtime edits exist; review before promotion")
        print("PASS: Saved draft is runtime-equivalent; preserving editor metadata")
    else:
        print("PASS: No saved draft found")

    candidate = deepcopy(draft if draft is not None else baseline)
    action = find_one(candidate["Actions"], "Identifier", AGENT)
    action["Parameters"]["SpeechRecognitionConfiguration"]["SpeechRecognitionEngine"] = desired
    metadata = candidate.setdefault("Metadata", {})
    metadata.update(name=LIVE, status="PUBLISHED")
    metadata.pop("hash", None)
    editor = metadata.get("ActionMetadata", {}).get(AGENT, {})
    speech = editor.get("parameters", {}).get("SpeechRecognitionConfiguration", {})
    if "SpeechRecognitionEngine" in speech:
        label = speech["SpeechRecognitionEngine"]
        if isinstance(label, dict):
            label["displayName"] = ("Speech to speech" if desired == NEW
                                    else "Amazon Connect agentic voice (recommended)")
    if normalize(candidate) != (start, actions, desired):
        raise ValueError("Candidate has unintended runtime differences")
    if not args.apply:
        print("Read-only preview. Add --apply to publish the change.")
        return

    os.umask(0o077)
    root = Path.home() / "Neptune-Private-Backups" / "B02"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="live-promotion-", dir=root))
    for name, graph in (("live-before.json", baseline), ("test-reference.json", reference),
                        ("live-candidate.json", candidate), ("live-draft-before.json", draft)):
        (folder / name).write_text(json.dumps(graph, indent=2), encoding="utf-8")
    print("Private backups:", folder, flush=True)
    if describe(live["Id"])["Content"] != before["Content"] or (
            describe(test["Id"])["Content"] != tested["Content"]) or saved() != draft:
        raise ValueError("Flow changed during preflight; stopped before write")
    client.update_contact_flow_content(InstanceId=iid, ContactFlowId=live["Id"],
                                       Content=json.dumps(candidate))
    after = describe(live["Id"])
    published = json.loads(after["Content"])
    (folder / "live-after.json").write_text(json.dumps(published, indent=2), encoding="utf-8")
    if after["Status"] != "PUBLISHED" or after["Name"] != LIVE or (
            normalize(published) != (start, actions, desired)):
        raise ValueError("Post-write validation failed; inspect live flow and backup")
    if describe(test["Id"])["Content"] != tested["Content"]:
        raise ValueError("Test reference changed concurrently; review")
    print("PASS: Published", LIVE)
    print("PASS: Live engine verified:", desired)
    print("PASS: Other runtime actions and routing preserved")
    print("No phone associations changed. Perform a live smoke test.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError, OSError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
