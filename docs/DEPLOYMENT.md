# Deployment procedure

## Infrastructure (already provisioned in account 690405831841)

- DNS: `neptune.hireedwardthornton.click`
- Route 53 zone: `Z006160125GQ45NREN3EF`
- CloudFront: `E3GSYLGJJFG7RR`
- S3: `neptune-insurance-690405831841-us-east-1` (private)
- ACM: certificate in us-east-1 (issued)

The bootstrap `deploy_neptune_subdomain.py` can create/update billable resources. Do **not** run it for ordinary HTML/CSS/JS updates. Use `bash scripts/publish_site.sh` instead after reviewing changes.

## Publish the December 1 notification pages

The GitHub update changes only `neptune-insurance.html` and `neptune-insurance/index.html` on the two websites. Use the targeted publisher for those pages:

```bash
bash ~/NeptuneInsurance/scripts/publish_notification_pages.sh --dry-run
bash ~/NeptuneInsurance/scripts/publish_notification_pages.sh --apply
```

It works from any directory, checks the AWS account and local inputs, resolves bucket regions, backs up the local case study, uploads two explicit keys, waits for scoped invalidations, and verifies that both public responses match the source bytes. A failed upload/invalidation/verification exits without the final `BOTH UPDATED PAGES PUBLISHED AND VERIFIED` marker. A failed run can leave an earlier step applied; inspect its output before resuming. The script performs no recursive sync, deletes or ACL changes, and does not publish the personal portfolio homepage or runtime configuration.

[Scoped managed-policy JSON](../notifications/iam/website-page-publisher.json) grants `s3:GetBucketLocation` for the two destination buckets, `s3:PutObject` for the two changed HTML keys, and `cloudfront:CreateInvalidation` / `cloudfront:GetInvalidation` for the two existing distributions. Create it under **IAM → Policies** as `NeptuneWebsitePagePublisher`, then attach it through the existing Edward-only `NeptuneWebsiteEmailReplyReaders` group using an identity authorized to grant those permissions. This separate policy avoids Edward's full inline-policy/direct-attachment allowances and is not rewritten by the notification installer. These rights authorize the targeted publisher; they do not authorize a full-site sync.

The existing Hire Edward publisher uses a relative `./hireedward` source and must run from `$HOME`. The observed invocation from the Neptune repository failed to find that directory and nevertheless printed a completion line after a denied invalidation. The Neptune full-site publisher separately encountered a denied HTML upload. Neither failure output establishes successful website publication. The targeted publisher was added to make success/failure explicit; nine fake-CLI tests cover paths, dry-run behavior, permissions failures and stale public content without AWS access.

## Test and deploy

```bash
cd ~/NeptuneInsurance
bash scripts/verify_site.sh
bash scripts/publish_site.sh
```

`publish_site.sh` asks for confirmation, checks the expected AWS account, syncs only the Neptune website folder, and requests CloudFront invalidation. It does **not** touch the portfolio distribution or delete S3 objects.

## Portfolio (different deployment)

```bash
python3 install_neptune.py /actual/path/to/portfolio --dry-run
python3 install_neptune.py /actual/path/to/portfolio
```

Review `index.html`, `neptune-insurance.html`, and the SVG card artwork. Use your normal portfolio deployment workflow to publish the changes.
