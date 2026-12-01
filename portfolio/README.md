# Portfolio source snapshots

`index.html` is the current Hire Edward portfolio homepage snapshot, including Neptune first, AncestorIQ second, and Dialogflow third. Neptune uses the same single case-study link pattern as the other cards.

The matching case study lives at the repository root, `neptune-insurance.html`. The existing format, hero, images, styles, scripts, links and homepage are retained. Progress now shows all 14 core days complete, accepted November 28, 2026. The Day 14 capstone, architecture defense and operational handoff are reflected in the existing milestone format; the SDK stack now explicitly names Boto3 and links the Lambda source. Working SMS/email/manual Task evidence is retained. B01 recording implementation and functional tests are complete (owner-confirmed November 29, 2026); B02 Nova 2 Sonic is next, followed by B03 cleanup/regression and recording access/retention verification. The associated artwork remains `assets/neptune-share.png`.

These are the canonical copies of the portfolio files updated with this Neptune milestone. This progress update changes the case study only; the homepage, project order, other cards and all artwork are retained. This folder is not a standalone website: the homepage still references the existing portfolio's other pages and assets. Keep those in the existing `~/hireedward` folder.

## Sync the existing laptop portfolio

After pulling this repository, run:

```bash
bash ~/NeptuneInsurance/scripts/sync_portfolio.sh
```

The script copies only the homepage, Neptune case study, and preview artwork into the existing `~/hireedward` folder. You can supply a different existing portfolio directory as its first argument. It does not run Git commands, upload to AWS, or invalidate CloudFront. Website publication remains a separate operation.

For routine updates to these files, use this copy script. `install_neptune.py` is the earlier card/bootstrap installer and can rewrite the homepage card placement.


## Publish the updated case study with the existing Hire Edward bash

The source repository is `~/NeptuneInsurance`; the existing portfolio is `~/hireedward`. For this case-study-only update, copy the one changed HTML file so unrelated local homepage edits are retained:

```bash
cd ~/NeptuneInsurance &&
git pull --ff-only origin main &&
cp neptune-insurance.html ~/hireedward/neptune-insurance.html &&
cd ~ &&
bash ./deploy-hireedward.sh
```

The owner's existing `~/deploy-hireedward.sh` publishes the Hire Edward portfolio. It is separate from `scripts/publish_site.sh`, which publishes the Neptune customer demo. The GitHub/source closeout does not itself execute that laptop script or claim a new public deployment.

## December 1: notification extension

The existing `neptune-insurance.html` now includes the verified SMS/email website-link journey, typed email collection, consent/correction controls and production app/flow publication. This release changes the Neptune case study and customer-site FAQ; the portfolio homepage is unchanged.

Publish the two changed HTML files with the targeted publisher, which resolves source paths independently of the calling directory:

```bash
git -C ~/NeptuneInsurance pull --ff-only origin main
bash ~/NeptuneInsurance/scripts/publish_notification_pages.sh --apply
```

It copies the Neptune case study into the existing local portfolio, uploads only that page and the Neptune customer-site index, waits for their CloudFront invalidations and compares both public HTML responses with the source. It stops on any failure. No personal portfolio homepage, asset or AWS runtime resource is changed. Required publishing permissions and the separate full-site workflows are documented in [deployment](../docs/DEPLOYMENT.md).

The existing `~/deploy-hireedward.sh` resolves `./hireedward` relative to its working directory and must be invoked from the home directory. Its printed completion message alone is not deployment evidence; the observed run continued after AWS errors. Use the targeted publisher for this two-page release instead of syncing the entire portfolio.
