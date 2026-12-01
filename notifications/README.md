# Consented website links by SMS and email

The December 1, 2026 extension lets a caller request a Neptune website link by text, choose email collected through a typed SMS reply, or skip. The original greeting and Billing/Claims continuation are retained.

The owner confirmed the complete live test worked. Supplied terminal output subsequently confirmed the existing application deployment was promoted to `production` with its tested build and alias preserved, and `Neptune-Inbound-Voice-Production` was published and verified. See [release evidence and runbook](../docs/NOTIFICATIONS.md).

## Source inventory

| File | Responsibility |
| --- | --- |
| `lambda/notification_sender.py` | Consent gate, US phone normalization, SMS/SES send, explicit accepted/failed/uncertain results |
| `lambda/email_by_sms.py` | Start an outbound Connect SMS contact; validate the literal typed email; expire and deduplicate requests; invoke the sender |
| `acxd/email_sms_patch.mjs` | Add an email-specific clone of the existing phone/consent path while preserving original SMS and skip routing |
| `connect/flows.py` | Build the text collector and the combined sender switch; validate transition targets |
| `connect/association.py` | Preserve the existing SMS association using the imported Connect phone ARN and normalized flow IDs |
| `tests/` | Synthetic runtime, sender, routing, association and ACXD regression checks |

These are sanitized implementation references extracted from the authored runtime, delivery repair and flow builders. Runtime fixtures use synthetic account/resource IDs and email/phone destinations. The page-publisher tests use the known website bindings through fake CLI executables and make no network or AWS requests. The sender's portable configuration wrapper uses environment variables and a minimal HTML template; the deployed service retains the lab's approved originator, verified sender and branded template. Private provisioning state, IAM bootstrap installers, account-bound deployment scripts and raw AWS exports stay outside this public package. This directory does not deploy a production system by itself.

## Offline checks

Use a separate test environment:

```bash
python3 -m venv .venv-notifications
.venv-notifications/bin/python -m pip install -r notifications/requirements.txt
.venv-notifications/bin/python -m unittest discover -s notifications/tests -p 'test_*.py'
node notifications/tests/test_acxd_flow.mjs
```

The suite has 33 Python tests (24 runtime/flow checks and nine fake-CLI publisher checks) plus the Node flow checks. Provider calls are replaced with fakes and destinations use example data. Test credentials are confined to the test process. These checks send no SMS, email or call and do not replace live delivery verification.

## Runtime configuration

`email_by_sms.py` expects `REQUEST_TABLE`, `INSTANCE_ID`, `COLLECTOR_FLOW_ID`, `CONNECT_PHONE_ARN` and `NOTIFICATION_FUNCTION_ARN`. The table has a string partition key `pk` and TTL attribute `expiresAt`. The request starter receives Connect's `Details.ContactData.ContactId` plus `Details.Parameters.phone` and `consent`.

`notification_sender.py` expects `WEBSITE_URL`, `SMS_ORIGINATION_ID` and `EMAIL_FROM`. The originator must already be approved for the intended use, and the sender must be verified in SES. A production application also needs the corresponding scoped runtime permissions, Connect/Lex invocation permissions, number associations, bot locale/version/alias and flow deployment. Credentials never belong in these files.

Configure the Lex `Email` slot as **Optional**, retain a slot priority of `1`, and enable fulfillment hooks for both `CollectEmail` and `FallbackIntent`. The hook validates `inputTranscript`; an NLU-normalized slot is not the destination of record. Invalid replies return `ElicitIntent` with request/attempt attributes preserved.

The existing `AMAZON_SPEECH_TO_SPEECH` setting for the insurance conversation was preserved. Extending a consistent Nova 2 Sonic voice across the remaining call is a separate next enhancement.

## Publishing the two website pages

`../scripts/publish_notification_pages.sh` is a separate operator utility for the two changed HTML pages. It does not deploy the notification runtime. Its scoped IAM policy is in `iam/website-page-publisher.json`; see [deployment](../docs/DEPLOYMENT.md) for the full procedure. Upload/invalidation/public-content checks must all pass before the script prints completion.
