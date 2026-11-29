"""Read-only preflight: validate the B02 voice settings and routing graph."""
import json
from copy import deepcopy

import boto3
from botocore.exceptions import ClientError
from discover_flows import find_one

VOICE = "Neptune AI Voice"
AGENT = "Neptune Agentic CX"


def normalize(graph):
    """Normalize only the generated language-child ID, retaining its wiring."""
    graph = deepcopy(graph)
    actions = graph["Actions"]
    voice = find_one(actions, "Identifier", VOICE)
    child_id = voice["Transitions"]["NextAction"]
    child = find_one(actions, "Identifier", child_id)
    if voice["Type"] != "UpdateContactTextToSpeechVoice":
        raise ValueError("Unexpected voice action type")
    if voice["Parameters"] != {"TextToSpeechVoice": "Joanna"}:
        raise ValueError("Unexpected voice configuration")
    if (child["Type"] != "UpdateContactData"
            or child["Parameters"] != {"LanguageCode": "en-US"}
            or not child_id.startswith(VOICE + "-")):
        raise ValueError("Unexpected language configuration")
    canonical = VOICE + "-LANGUAGE"
    if any(a["Identifier"] == canonical for a in actions):
        raise ValueError("Normalization identifier collision")
    child["Identifier"] = canonical
    for action in actions:
        transitions = action["Transitions"]
        for transition in [transitions, *transitions.get("Errors", []),
                           *transitions.get("Conditions", [])]:
            if transition.get("NextAction") == child_id:
                transition["NextAction"] = canonical
    indexed = {a["Identifier"]: a for a in actions}
    if len(indexed) != len(actions):
        raise ValueError("Duplicate action identifiers")
    agent = indexed[AGENT]
    engine = agent["Parameters"]["SpeechRecognitionConfiguration"].pop(
        "SpeechRecognitionEngine")
    return graph["StartAction"], indexed, engine


def validate_graph(start, actions):
    reached, pending = set(), [start]
    while pending:
        key = pending.pop()
        if key in reached:
            continue
        if key not in actions:
            raise ValueError("Missing transition target")
        reached.add(key)
        t = actions[key]["Transitions"]
        pending.extend(x["NextAction"] for x in
                       [t, *t.get("Errors", []), *t.get("Conditions", [])]
                       if "NextAction" in x)
    if len(reached) != len(actions):
        raise ValueError("Unreachable actions")
    return len(reached)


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
        InstanceId=instance, ContactFlowId=test["Arn"] + ":$SAVED")["ContactFlow"]
    if baseline["Status"] != "PUBLISHED" or draft["Status"] != "SAVED":
        raise ValueError("Expected published baseline and saved test draft")
    a, b = (json.loads(x["Content"]) for x in (baseline, draft))
    old_start, old, old_engine = normalize(a)
    new_start, new, new_engine = normalize(b)
    if (old_engine, new_engine) != ("AMAZON_AGENTIC_VOICE", "AMAZON_SPEECH_TO_SPEECH"):
        raise ValueError("Unexpected speech engine configuration")
    count = validate_graph(new_start, new)
    if old_start != new_start or old != new:
        raise ValueError("Unexpected runtime action or wiring difference")
    print("PASS: Joanna and en-US preserved")
    print("PASS: Speech-to-speech configured")
    print("PASS: All", count, "actions reachable")
    print("PASS: Runtime graph identical except speech engine and generated language ID")
    print("No AWS resources modified. Exact underlying model remains unverified.")


if __name__ == "__main__":
    try:
        main()
    except ClientError as exc:
        print("AWS API error:", exc.operation_name, exc.response["Error"]["Code"])
        raise SystemExit(1)
    except (ValueError, KeyError) as exc:
        print("STOP:", str(exc))
        raise SystemExit(1)
