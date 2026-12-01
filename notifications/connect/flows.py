"""Pure Connect flow builders; these functions do not publish or change AWS resources."""
import copy

FLOW_NAME = "Neptune-EmailBySms-Collector"

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def collector_content(alias_arn):
    return {"Version": "2019-10-30", "StartAction": "enableLogging", "Metadata": {"name": FLOW_NAME}, "Actions": [
        {"Identifier": "enableLogging", "Type": "UpdateFlowLoggingBehavior", "Parameters": {"FlowLoggingBehavior": "Enabled"},
         "Transitions": {"NextAction": "collectTypedEmail"}},
        {"Identifier": "collectTypedEmail", "Type": "ConnectParticipantWithLexBot", "Parameters": {
            "Text": "Neptune Insurance: Reply with your complete email address to receive our website link by email. Reply STOP to opt out.",
            "LexV2Bot": {"AliasArn": alias_arn}, "LexTimeoutSeconds": {"Text": "900"},
            "LexSessionAttributes": {"neptuneEmailRequestId": "$.Attributes.neptuneEmailRequestId", "neptuneCustomerPhone": "$.CustomerEndpoint.Address"}},
         "Transitions": {"NextAction": "disconnect", "Errors": [
             {"ErrorType": "NoMatchingCondition", "NextAction": "disconnect"},
             {"ErrorType": "InputTimeLimitExceeded", "NextAction": "expired"},
             {"ErrorType": "NoMatchingError", "NextAction": "technical"}]}},
        {"Identifier": "expired", "Type": "MessageParticipant", "Parameters": {"Text": "This Neptune email request has expired. Please request a new one when you contact us."},
         "Transitions": {"NextAction": "disconnect", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "disconnect"}]}},
        {"Identifier": "technical", "Type": "MessageParticipant", "Parameters": {"Text": "We couldn't complete this email request. Please contact Neptune for help."},
         "Transitions": {"NextAction": "disconnect", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "disconnect"}]}},
        {"Identifier": "disconnect", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}}
    ]}

def connect_test_content(original, function_arn):
    result = copy.deepcopy(original)
    actions = {a["Identifier"]: a for a in result["Actions"]}
    consent = actions["WebsiteLink notificationConsent"]
    require(actions["WebsiteLink sendNotification"]["Type"] == "InvokeLambdaFunction", "Existing notification sender missing.")
    root = "EmailBySms "
    choose = root + "chooseSender"
    for edge in consent["Transitions"]["Conditions"]:
        require(edge["NextAction"] in {"WebsiteLink sendNotification", choose}, "Consent routing changed independently.")
        edge["NextAction"] = choose
    resume = "Check Neptune Hours"
    def prompt(identifier, text):
        return {"Identifier": root + identifier, "Type": "MessageParticipant", "Parameters": {"Text": text},
                "Transitions": {"NextAction": resume, "Errors": [{"ErrorType": "NoMatchingError", "NextAction": resume}]}}
    added = [
        {"Identifier": choose, "Type": "Compare", "Parameters": {"ComparisonValue": "$.AgenticCX.ContextVariables.notificationChannel"},
         "Transitions": {"NextAction": "WebsiteLink sendNotification", "Conditions": [{"NextAction": root + "startRequest", "Condition": {"Operator": "Equals", "Operands": ["email_request"]}}],
                         "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": "WebsiteLink sendNotification"}]}},
        {"Identifier": root + "startRequest", "Type": "InvokeLambdaFunction", "Parameters": {
            "LambdaFunctionARN": function_arn, "InvocationTimeLimitSeconds": "8", "InvocationType": "SYNCHRONOUS",
            "LambdaInvocationAttributes": {"phone": "$.AgenticCX.ContextVariables.notificationPhone", "consent": "$.AgenticCX.ContextVariables.notificationConsent"},
            "ResponseValidation": {"ResponseType": "STRING_MAP"}},
         "Transitions": {"NextAction": root + "requestResult", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": root + "uncertain"}]}},
        {"Identifier": root + "requestResult", "Type": "Compare", "Parameters": {"ComparisonValue": "$.External.resultCode"},
         "Transitions": {"NextAction": root + "failed", "Conditions": [
             {"NextAction": root + "requested", "Condition": {"Operator": "Equals", "Operands": ["EMAIL_REQUESTED"]}},
             {"NextAction": root + "uncertain", "Condition": {"Operator": "Equals", "Operands": ["UNKNOWN"]}}],
             "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": root + "failed"}]}},
        prompt("requested", "Please reply to the text conversation with your complete email address. Let's continue with your call."),
        prompt("failed", "I couldn't start the email request by text. Let's continue with your call."),
        prompt("uncertain", "I couldn't confirm whether the email request text started. Please check your messages before requesting it again. Let's continue with your call.")]
    for action in added:
        actions[action["Identifier"]] = action
    result["Actions"] = list(actions.values())
    for action in original["Actions"]:
        if action["Identifier"] == "WebsiteLink notificationConsent":
            continue
        if not action["Identifier"].startswith(root):
            require(actions[action["Identifier"]] == action, "Original action modified: " + action["Identifier"])
    validate_graph(result)
    require(actions["Neptune Agentic CX"]["Parameters"]["SpeechRecognitionConfiguration"]["SpeechRecognitionEngine"] == "AMAZON_SPEECH_TO_SPEECH", "Main Sonic configuration changed.")
    return result

def validate_graph(flow):
    names = {a["Identifier"] for a in flow["Actions"]}
    require(len(names) == len(flow["Actions"]), "Duplicate Connect action IDs.")
    require(flow["StartAction"] in names, "Start action missing.")
    for action in flow["Actions"]:
        trans = action.get("Transitions", {})
        targets = [trans.get("NextAction")] + [e.get("NextAction") for key in ("Errors", "Conditions") for e in trans.get(key, [])]
        require(all(target in names for target in targets if target), "Missing Connect transition target.")
