import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).parent.parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


flows = module("notification_flows", "connect/flows.py")
association = module("notification_association", "connect/association.py")
FUNCTION = "arn:aws:lambda:us-west-2:123456789012:function:NeptuneEmailBySms"
PHONE = "arn:aws:connect:us-west-2:123456789012:phone-number/example"
FLOW = "example-chat-flow"
FLOW_ARN = "arn:aws:connect:us-west-2:123456789012:instance/example/contact-flow/" + FLOW


class Missing(Exception):
    pass


class Client:
    class exceptions:
        ResourceNotFoundException = Missing

    def __init__(self, current=FLOW_ARN):
        self.current = current
        self.reads = []
        self.writes = []

    def get_flow_association(self, **parameters):
        self.reads.append(parameters)
        if self.current is None:
            raise Missing()
        return {"FlowId": self.current}

    def associate_flow(self, **parameters):
        self.writes.append(parameters)
        self.current = FLOW_ARN


class FlowTests(unittest.TestCase):
    def fixture(self):
        return json.loads((ROOT / "tests/fixtures/combined-flow.json").read_text())

    def test_original_actions_sonic_and_sender_retained(self):
        original = self.fixture()
        baseline = copy.deepcopy(original)
        candidate = flows.connect_test_content(original, FUNCTION)
        self.assertEqual(original, baseline)
        self.assertEqual(flows.connect_test_content(candidate, FUNCTION), candidate)
        self.assertEqual(len(candidate["Actions"]), len(original["Actions"]) + 6)
        before = {a["Identifier"]: a for a in original["Actions"]}
        after = {a["Identifier"]: a for a in candidate["Actions"]}
        for name in before:
            if name != "WebsiteLink notificationConsent":
                self.assertEqual(after[name], before[name])
        self.assertEqual(after["Neptune Agentic CX"]["Parameters"]["SpeechRecognitionConfiguration"]["SpeechRecognitionEngine"], "AMAZON_SPEECH_TO_SPEECH")
        self.assertEqual(after["EmailBySms chooseSender"]["Transitions"]["NextAction"], "WebsiteLink sendNotification")

    def test_all_email_results_continue_to_original_routing(self):
        result = flows.connect_test_content(self.fixture(), FUNCTION)
        for name in ("requested", "failed", "uncertain"):
            node = next(a for a in result["Actions"] if a["Identifier"] == "EmailBySms " + name)
            self.assertEqual(node["Transitions"]["NextAction"], "Check Neptune Hours")

    def test_collector_passes_request_and_phone_to_hook(self):
        result = flows.collector_content("arn:aws:lex:us-west-2:123456789012:bot-alias/EXAMPLEBOT/EXAMPLEALS")
        flows.validate_graph(result)
        capture = next(a for a in result["Actions"] if a["Identifier"] == "collectTypedEmail")
        self.assertEqual(capture["Parameters"]["LexSessionAttributes"], {
            "neptuneEmailRequestId": "$.Attributes.neptuneEmailRequestId",
            "neptuneCustomerPhone": "$.CustomerEndpoint.Address",
        })

    def test_imported_arn_finds_existing_route_without_write(self):
        client = Client()
        association.ensure_sms_association(client, "example-instance", PHONE, FLOW)
        self.assertEqual(client.writes, [])
        self.assertTrue(all(r["ResourceId"] == PHONE for r in client.reads))

    def test_new_route_accepts_full_flow_arn_on_readback(self):
        client = Client(None)
        association.ensure_sms_association(client, "example-instance", PHONE, FLOW)
        self.assertEqual(len(client.writes), 1)
        self.assertEqual(client.writes[0]["ResourceId"], PHONE)

    def test_existing_other_route_is_preserved(self):
        client = Client("other-flow")
        self.assertEqual(association.ensure_sms_association(client, "example-instance", PHONE, FLOW)["FlowId"], "other-flow")
        self.assertEqual(client.writes, [])

    def test_source_sms_arn_is_rejected_before_calling_aws(self):
        client = Client()
        with self.assertRaises(ValueError):
            association.ensure_sms_association(client, "example-instance", "arn:aws:sms-voice:us-west-2:123456789012:phone-number/example", FLOW)
        self.assertEqual(client.reads, [])


if __name__ == "__main__":
    unittest.main()
