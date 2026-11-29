# Neptune SDK automation

B02 uses direct AWS SDK for Python (Boto3) calls, not Python subprocess wrappers around AWS CLI commands.

## Local setup

Use the existing virtual environment, or create it if needed:

```bash
python3 -m venv ~/.venvs/neptune-sdk
source ~/.venvs/neptune-sdk/bin/activate
python -m pip install -r scripts/sdk/requirements.txt
```

Open the repo in VS Code with `code .` and select the existing virtual environment interpreter. Run:

```bash
python scripts/sdk/discover_flows.py
```

Optional: use `--profile` to select an existing AWS profile. No credentials belong in source control. The default region, instance alias and flow name match the Neptune lab.

The script lists instances and contact flows, describes the published flow, saves a private backup outside GitHub, and reports the Agentic CX speech engine. Required AWS read permissions: connect:ListInstances, connect:ListContactFlows and connect:DescribeContactFlow. The discovery script performs no create/update/publish operations. Live functional testing and exact model confirmation are separate checkpoints.

Do not commit actual flow backups or private cloud identifiers. Keep the public sanitized export in connect/flows separate.

## B02 script inventory

| Script | Purpose | AWS mutation |
| --- | --- | --- |
| discover_flows.py | Discover resources, back up published flow privately, inspect speech engine | None |
| create_sonic_test_flow.py | Create isolated unpublished copy; verify published baseline unchanged | Create draft only |
| compare_sonic_flow.py | Compare published and saved action configurations | None |
| validate_sonic_flow.py | Validate Joanna/en-US, normalize generated language action identifier, check graph reachability and isolate the intended speech-engine change | None |
| publish_sonic_test_flow.py | Preflight, private backups, guarded publication and read-back | Publish test flow only with --apply |
| test_sonic_voice.py | Initiate one consented outbound API test call to the published test flow | One billable call after confirmation |

Owner terminal evidence confirms discovery, draft creation, comparison and the saved AMAZON_SPEECH_TO_SPEECH value. Joanna and en-US were confirmed with an inline Boto3 inspection. Owner terminal evidence confirms the reusable preflight passed (28 reachable actions), and the isolated test flow was published and verified with the original flow unchanged. The outbound test script was executed twice and denied with AccessDeniedException. The owner reported all four live tests passed using the existing voice number temporarily associated with the isolated test flow, and confirmed restoration of the original association. Five scripts passed; exact model identity remains unverified. See [B02 closeout](../../docs/B02.md). No raw exports, credentials or recordings are included.

## Production promotion (new; execution not yet verified)

`python scripts/sdk/promote_sonic_to_live.py` previews promotion without writes. Add `--apply` to publish only the tested speech-engine change to the existing live flow, with private backups, draft conflict checks and read-back. Use `--rollback --apply` to return to the original engine if the runtime baseline still matches. Avoid concurrent edits and conduct a live smoke test after each change. No number association changes. Exact model identity remains unverified.
