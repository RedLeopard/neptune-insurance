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

The script lists instances and contact flows, describes the published flow, saves a private backup outside GitHub, and reports the Agentic CX speech engine. Required AWS read permissions: connect:ListInstances, connect:ListContactFlows and connect:DescribeContactFlow. No create/update/publish operations are performed. Live execution and Nova 2 Sonic model confirmation are separate checkpoints.

Do not commit actual flow backups or private cloud identifiers. Keep the public sanitized export in connect/flows separate.
