# Website-link notifications — December 1, 2026

## Completed customer journey

The original Neptune welcome/disclosure is followed by a bounded website-link offer: text, email or skip, with voice and keypad choices. Phone capture accepts spoken US digits or keypad entry, reads the number digit by digit, obtains explicit permission and supports correction. The call then continues to the existing hours and Billing/Claims routing.

- **Text:** the confirmed mobile number receives the website link through AWS End User Messaging SMS.
- **Email:** the caller confirms a mobile number and consents to a text asking for an email address. A separate Connect SMS contact asks for the full typed address. The fulfillment hook validates the literal reply and calls the existing SES sender.
- **Skip or service failure:** the website-link branch rejoins normal call routing. An unknown provider outcome is described as uncertain; acceptance is not represented as confirmed delivery.

## Architecture

```mermaid
flowchart TD
    Offer[Website-link choice] -->|Text| Consent[Confirm phone and consent]
    Offer -->|Email| Request[Confirm phone and request text]
    Offer -->|Skip| Continue[Original Billing and Claims routing]
    Consent --> Sender[Notification Lambda]
    Sender --> SMS[SMS website link]
    Request --> Contact[Connect outbound SMS contact]
    Contact --> Hook[Lex fulfillment hook]
    Hook -->|Literal typed email| Sender
    Sender --> SES[SES website email]
    Consent --> Continue
    Request --> Continue
```

The voice call does not wait for the email reply. The SMS contact carries the request ID and customer phone into Lex session attributes; DynamoDB binds them to the initiating voice contact. This is purpose-specific notification correlation, not general customer authentication or omnichannel identity continuity.

### State and delivery controls

| Control | Implemented behavior |
| --- | --- |
| Consent | Both the request starter and sender reject missing permission before sending |
| Phone format | Accept 10 US digits or 11 beginning with 1; normalize to E.164; reject arbitrary spoken text |
| Email destination | Validate the complete literal `inputTranscript`; ignore incomplete or rewritten Lex slot values |
| Expiry | Enforce a 15-minute request expiry in the handler independently of DynamoDB TTL cleanup |
| Request binding | Require matching request ID and normalized phone |
| Duplicate handling | Stable outbound-contact client token; conditional transition to `PROCESSING` before one fulfillment attempt |
| Uncertain outcome | Preserve uncertainty and suppress an automatic email resend |
| Storage | Store an email hash rather than the raw address in the request registry |
| Voice recovery | Keep number correction, bounded retries and all notification outcomes connected to normal routing |

AWS handles reserved STOP/HELP keywords for the existing number's managed opt-out configuration. The Lambda's cancel/skip behavior is not a replacement for that platform opt-out handling.

## Decisions and fixes that mattered

1. **Move exact email entry to text.** Voice capture repeatedly dropped letters or the at-sign. A valid email was arriving at the sender as a string without `@`; the sender correctly rejected it. Typed SMS collection removes spelling from the voice critical path.
2. **Keep Lex email recognition optional.** A required `AMAZON.EmailAddress` slot blocked fulfillment when Lex resolved only part of a valid reply. Making the slot optional lets the hook validate the original text. The optional slot still needs a priority for the locale build. Both recognized and fallback intents invoke the same fulfillment logic; retries elicit a new raw reply.
3. **Listen before branching.** Earlier unconditional exits could bypass user-choice listening. Capture branches now use explicit input-presence conditions, clear stale values and route a declined confirmation back to capture.
4. **Read digits as digits.** SSML digit readback addresses whole-number pronunciation. Speech/keypad capture and number correction were retained in the email-specific clone.
5. **Use the imported Connect phone ARN for association lookup.** In the supplied live comparison, the End User Messaging ARN returned `ResourceNotFoundException` while the imported Connect ARN returned the existing chat-flow association. Treating that failed lookup as an absent route led to unnecessary association attempts. The corrected lookup preserved the established route. Read-back flow ARNs are normalized before comparison with IDs.
6. **Promote the existing deployment.** An additional app deployment was rejected by the deployment-items limit. Updating the existing deployment's environment to `production` kept the tested build and alias. Test and production flows consequently share that app deployment; future development isolation requires a separate app/deployment strategy.
7. **Scope creation-time tagging explicitly.** Production flow creation required `connect:TagResource` in addition to `connect:CreateContactFlow`. The added grant is restricted to flow resources in the lab instance and the two requested tag values `NeptuneFeature=EmailBySms` and `Purpose=ProductionVoice`. Original permissions and tags were retained.

## Verification record

| Evidence | Observed result |
| --- | --- |
| Supplied SMS sender log | Provider returned `ACCEPTED` and a message ID |
| Safe live collector probes | Valid and invalid typed examples with no active request reached the rejection hook; no notification was sent |
| Combined live call | Owner confirmed the complete email-by-SMS experience worked |
| Production promotion output | Greeting/routing/Sonic comparisons passed; app status `deployed`; alias preserved; production flow published and read back successfully |
| Rollback preparation | Published main and tested flow backups plus saved main content captured; original main flow retained |
| Public source checks | 24 Python tests and Node flow checks passed offline using synthetic destinations |

Final public-number assignment and its post-cutover call are operator actions below. Flow publication alone is not evidence that a phone-number association changed. The existing speech-to-speech engine is preserved; the next full-call Nova 2 Sonic refinement is not part of this release.

## Operate and roll back

The operator's private project is `~/neptune-notification-service`; raw backups and local production-state files remain there. The release helper is `promote_neptune_production.py`. It checks the original actions, preserves the tested application build/alias, publishes a production copy and leaves public-number assignment as the final step.

1. Require `PRODUCTION FLOW PUBLISHED AND VERIFIED` before cutover.
2. In Connect, open **Channels → Phone numbers → 1-800-810-5374** and select **Neptune-Inbound-Voice-Production** as Contact flow/IVR. Save.
3. Call the public number. Check the original greeting, text link, email request text and typed reply, email receipt, skip, number correction/keypad path and Billing/Claims continuation.
4. If a regression occurs, set the voice number back to **Neptune-Inbound-Voice**. This restores the previous voice entry without deleting notification resources or modifying the separate SMS number's chat association.

For a send failure, inspect the matching Connect block and `/aws/lambda/NeptuneNotificationService` or `/aws/lambda/NeptuneEmailBySms` outcome. Distinguish `INVALID_PHONE`, `INVALID_EMAIL`, `CONSENT_REQUIRED`, `FAILED`, `UNKNOWN` and `ACCEPTED`. Check request binding/expiry and SMS opt-out state before retrying. Do not publish destination values, transcripts, raw state, contact IDs or private backups.

## Source and deployment boundaries

[Implementation and offline checks](../notifications/README.md) contain sanitized source. The portable sender wrapper has environment-based configuration and a minimal example template; it does not reproduce tenant-specific sender settings. Account-bound provisioning/promotion scripts remain in the operator's private project. Historical failure output is evidence of repair work, not a successful runtime test.

Updating this repository changes source and documentation. `scripts/publish_site.sh` publishes the Neptune customer website. For this release, `scripts/publish_notification_pages.sh` publishes only the changed case-study page and Neptune homepage, with fail-fast AWS calls and public-content verification. The legacy `~/deploy-hireedward.sh` expects the home directory as its working directory. Neither website publishing command deploys Connect, Lex or Lambda.

### Website publication correction

The first laptop publication attempt pulled the GitHub commit successfully but failed both website paths: the legacy portfolio publisher was run from the wrong directory and lacked cache-invalidation permission; the Neptune full-site upload lacked `s3:PutObject`. No successful website publication is inferred from its unconditional completion message. The replacement targeted publisher and separate publishing-policy example are documented in [deployment](DEPLOYMENT.md). Nine fake-CLI tests verify success/failure reporting; actual publication remains established by the operator's successful upload/invalidation/HTTP verification output.
