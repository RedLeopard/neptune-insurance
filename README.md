# Neptune Insurance | Enterprise Omnichannel CX Project

A fictional, portfolio-grade insurance website deployed to AWS with a working Amazon Connect customer-experience lab. **This is a demonstration, not a licensed insurer.** Do not enter real customer or sensitive insurance information.

**Live demo:** https://neptune.hireedwardthornton.click/  
**Voice demo:** [1-800-810-5374](tel:+18008105374) (synthetic demonstration; live claim lookup tested successfully)  
**Portfolio case study (after installation):** https://hireedwardthornton.click/neptune-insurance.html  

**Current milestone:** **14-day core bootcamp complete (14/14)**, closed November 28, 2026, following the owner's guided capstone and architecture defense. Working voice, web chat, two-way SMS, email replies and manual task delivery remain part of the lab baseline. Day 14 brought together reported live customer-journey exercises, operational evidence, five design decisions, five risks, staged expansion/rollback planning, a failure tabletop and the final architecture briefing. The 500-agent target is a reference design. Bonus B01 recording implementation and both recording tests completed November 29, 2026 (owner-reported playback and S3 WAV retrieval). Bonus B02 native speech-to-speech and SDK functional lab completed November 29, 2026; isolated deployment and owner-reported live tests passed, and the public number was restored. Exact Nova 2 Sonic model identity remains unverified. Next: B03 cleanup/regression, temporary IAM permission review and recording access/retention audit. See [Day 14 closeout](docs/DAY14.md), [operational runbook](docs/day13/RUNBOOK.md), and [build journal](PROGRESS.md).

## December 1 notification extension

The owner confirmed the complete live website-link journey worked: consented SMS delivery or email collected through a typed SMS reply, with phone/keypad capture, digit readback, correction and continuation into the existing Billing/Claims routing. The application was promoted to `production` using the tested build and preserved alias, and `Neptune-Inbound-Voice-Production` was published and verified with the original main flow retained for rollback. Public-number assignment is a separate operator step documented in the runbook.

[Notification architecture, evidence and runbook](docs/NOTIFICATIONS.md) · [Sanitized runtime, flow builders and tests](notifications/README.md)

## What's actually built

- Website-link notifications / December 1: AWS End User Messaging SMS and SES sender, literal typed-email collection through a separate Connect SMS contact and Lex fulfillment hook, DynamoDB request binding/expiry and duplicate suppression, original routing/Sonic preservation, and verified production app/flow preparation. See [source and offline checks](notifications/README.md).

- Capstone / Day 14: core complete (14/14), with guided voice/chat, lookup/guardrail, new-conversation context and operational evidence exercises reported complete. Authored the operational handoff, decision/risk register, failure response, 10-minute briefing outline and CIO explanation. New follow-up contract and failure response are tabletop/design outputs; they do not deploy new automation. See [Day 14](docs/DAY14.md).

- Reliability / Day 13: isolated `Neptune-Day13-Recovery-Chat`, visible runtime marker, synthetic contact-attribute guard, customer recovery to `IN_REVIEW`, direct `UNAUTHORIZED` ownership rejection, owner-reported agent recovery, and an operational incident/rollback runbook. Operator scripts and a sanitized A + context reference template are included. See [Day 13](docs/DAY13.md).

- Eight responsive pages under `neptune-insurance/`: home, coverage, claims, portal, support, about, privacy, terms.
- Interactive *simulated* claims workflow, sample policy portal, quote explorer, and scripted help preview. Browser claims stay local and are not sent to the phone flow. The homepage now embeds the real Neptune-WebChat widget; the owner published it and supplied the expected live greeting and Billing response.
- Amazon Connect voice entry: published `Neptune-Inbound-Voice` flow and existing toll-free number association, confirmed by the supplied export and number configuration. Logging, a voice/language block, channel/hours checks, a three-choice menu, one retry, Billing routing and an AI-to-Auto Claims escalation path are configured. The latest supplied export (34) contains 28 reachable actions, including the recording disclosure and audio recording configuration; all transition targets resolve. Representative live voice/Claims routing was exercised again during the owner-reported Day 14 capstone; the original Day 5 checklist remains historical evidence.
- Routing: Neptune-Claims and Neptune-Training retain Voice/Chat capacity 1 with no cross-channel concurrency. Claims also has Task/Email capacity 1. Auto Claims uses one Voice/Chat/Task/Email row at priority 1 and delay 0; duplicate queue rows with different priorities were rejected by the console. Neptune-To-AutoClaims was attached to Auto Claims and manual Task delivery to Elena passed. The Billing-to-Claims quick-connect transfer and two-way audio were subsequently completed in Day 12.
- Agentic CX Designer: `NeptuneInsurance` in `Neptune Insurance Lab`, with the [Day 7 conversation foundation](docs/DAY7.md) and a new Day 8 build/deployment reported. `NeptuneHumanHandoff`, `NeptuneSupervisorHandoff`, five typed context variables, an input guardrail and an output guardrail are configured. A supplied supervisor test transcript ends via **Escalation**; the general-human test was reported successful.
- Phone integration: the inbound flow now invokes the application on the Auto Claims branch and copies five returned context values before selecting the existing claims queue. AI errors retain a human queue fallback; Default ends the contact. The owner reported completing the live voice exercise during the Day 14 capstone; detailed segment-level results remain attributed to that guided report. The separate website chat widget now invokes NeptuneInsurance through Neptune-Inbound-Chat; real Claims and Billing chat handoffs were owner-reported successful.
- Insurance lookup: DynamoDB synthetic records, a scoped read-only Lambda role, field filtering, direct success/error tests and controlled timeout recovery. A tool-enabled module and Data request connect claim-reference capture to the backend. All eight direct checks passed, and a real phone lookup returned OK with the caller hearing IN_REVIEW. The owner confirmed the continuation fix and testing complete. Spoken-reference normalization and its offline security checks are committed. See [current evidence and next actions](terraform/LOOKUP_VERIFICATION.md).
- AWS SDK for Python (Boto3): the Day 9 `NeptuneInsuranceLookup` Lambda uses `boto3.resource("dynamodb")` and `Table.get_item()` to retrieve synthetic policy/claim records programmatically, with Botocore timeout/retry configuration and a table-scoped IAM role. This is direct AWS SDK integration in the runtime, distinct from Python scripts that orchestrate AWS CLI commands. See [Lambda source](terraform/lambda/neptune_insurance_lookup.py).
- Bonus B02: six reusable Python/Boto3 scripts for discovery, private backups, isolated draft creation, configuration comparison, graph validation, guarded deployment and an outbound call test helper. Five scripts passed; outbound API authorization remained blocked. Native speech-to-speech was verified in the published isolated flow; owner confirmed conversation, synthetic claim lookup, interruption, escalation and restoration of the public voice number. Exact model version is unverified. See [B02 closeout](docs/B02.md) and [SDK source](scripts/sdk/README.md).
- Bonus B01: configured automated interaction (IVR/AI) and agent/customer voice recording in `S3 Recording Node`, after the `Welcome Message` recording disclosure. Success returns to the hours check; Error and ChannelMismatch use the technical fallback. Conversational analytics remains off. Reused existing S3 storage configured with the AWS-managed `aws/connect` KMS key. The owner confirmed both recording tests, Contact Search playback and WAV retrieval from S3. Object-level encryption metadata, unauthorized-access denial and retention verification remain for B03. See [B01 closeout](docs/B01.md).
- Export provenance: the latest provided snapshot, `Neptune-Inbound-Voice (34).json`, contains Joanna, explicit `en-US`, the recording block and disclosure; source-account bindings are sanitized. No private audio or ContactIds are published.
- [Sanitized flow export and resource-binding guide](connect/README.md). Source-account resource identifiers are replaced with placeholders; reselect hours and queue resources before publishing an imported copy.
- Web chat and SMS: published Neptune-Inbound-Chat reuses NeptuneInsurance's Production alias, maps five handoff attributes and branches on customerIntent = Billing or AutoClaims. Segment Subtype connect:SMS selects entryChannel = SMS; other entries retain WebChat. The existing SMS originator is Active, its linked toll-free registration is Complete, and two-way Connect import plus a customer-to-Jordin-to-phone exchange were verified.
- Email: existing SES approval carried forward; AmazonConnectEmailSESAccessRole created and hireedwardthornton.click verified in Connect. Email-message and attachment storage reuse the private S3 bucket with explicit KMS configuration. Attachment CORS permits GET/PUT from the Neptune workspace origin. claims@hireedwardthornton.click uses Neptune-Inbound-Email and Auto Claims' reply address; Elena's inbound acceptance and return reply to the test inbox were owner-reported successful.
- Follow-up: Neptune-Claim-Followup is published; manual Task delivery passed. The normal messaging flow's after-hours Claims branch creates a linked Task and acknowledges only creation success; Billing has its own closed-hours message. Publication was reported after enabling Link to contact. No successful closed-branch test is claimed; that isolated test and voice callbacks were removed from current scope.
- Operations automation: Python orchestrated AWS CLI calls for resource discovery, JSON flow generation, backups, draft/published comparisons and post-write verification. These terminal scripts did not directly use Boto3 or constitute a CI/CD pipeline. IAM access was scoped through customer-managed policies after Edward's inline policy size limit was reached. Latest terminal-authored flow exports and reusable script packaging remain to be captured in source control.
- Security and operations / Day 11: both agents use the Agent security profile; historical analytics and recording/transcript permissions are disabled. The deployed lookup uses GetItem on NeptuneInsuranceLab only. Reviewed Connect storage associations versus bucket default encryption, captured flow/tool success evidence, restored the timeout to 3 seconds and LOOKUP_DELAY_SECONDS to 0 after the drill, and documented the proposed monitoring threshold and recovery runbook. See [Day 11](docs/DAY11.md), [data-protection plan](docs/Neptune_Day11_Data_Protection_Plan.pdf) and [threat model](docs/Neptune_Day11_Threat_Model.pdf).
- Dedicated AWS S3 bucket with private origin, CloudFront distribution with Origin Access Control, HTTPS certificate in ACM, and Route 53 aliases.
- Portfolio case study (`neptune-insurance.html`) and card installer (`install_neptune.py`) to keep the main portfolio's normal project format.

## Structure

```text
NeptuneInsurance/
├── neptune-insurance/         # Live website source (deployed separately)
│   ├── index.html
│   ├── coverage.html
│   ├── claims.html
│   ├── portal.html
│   ├── support.html
│   └── assets/
├── neptune-insurance.html     # Portfolio project case study
├── assets/                    # Portfolio project card artwork
├── connect/                   # Sanitized Amazon Connect flow and lab notes
├── terraform/                 # Lookup source/contracts/tests; Terraform adoption deferred
├── install_neptune.py        # Safe update to existing portfolio
├── deploy_neptune_subdomain.py # Infrastructure/bootstrap script (already deployed)
├── scripts/
│   ├── publish_site.sh       # Update live Neptune website without rebuilding infra
│   └── verify_site.sh        # Check live deployment
├── docs/                     # Architecture/security/operations notes
├── ROADMAP.md                # Backlog and checkpoints
└── PROGRESS.md               # Milestone journal
```

## Day-to-day workflow

1. Edit source locally, run `bash scripts/verify_site.sh`, and review your changes.
2. `git add . && git commit -m "Describe milestone" && git push` once your GitHub repository is configured.
3. `bash scripts/publish_site.sh` to publish *only* the Neptune customer site to the dedicated S3 bucket and invalidate CloudFront.
4. To sync the current portfolio homepage and Neptune case study locally, run `bash scripts/sync_portfolio.sh` (defaults to the existing `~/hireedward` folder). See [portfolio source notes](portfolio/README.md). This copies files only; deploy the portfolio separately when needed. Keep `install_neptune.py` for the earlier bootstrap workflow.

## Source control setup

Move `~/Downloads/NeptuneDeployment` to `~/NeptuneInsurance` from your Mac after backing up or checking that the destination does not already exist. The GitHub repository should be dedicated to Neptune; do not nest its `.git` inside another Git repository.

```bash
cd ~/NeptuneInsurance
git init -b main
git add .
git commit -m "Initial Neptune Insurance site and architecture baseline"
# If you use GitHub CLI (gh) and are logged in:
gh repo create RedLeopard/neptune-insurance --public --source=. --remote=origin --push
```

If GitHub CLI is not installed, create an **empty** GitHub repository named `neptune-insurance` under `RedLeopard` without a README, then:

```bash
git remote add origin https://github.com/RedLeopard/neptune-insurance.git
git push -u origin main
```

See `docs/SECURITY.md` before publishing publicly. Never commit AWS access keys, `.env` files, personal information, real customer data, or actual call recordings.

