#!/usr/bin/env bash
# Publish the two HTML files changed by the notification release.
set -Eeuo pipefail
umask 077
trap 'status=$?; echo "Publish stopped (exit $status). Completion was not confirmed." >&2; exit "$status"' ERR

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
portfolio_dir="${HOME}/hireedward"
case_source="$repo_root/neptune-insurance.html"
site_source="$repo_root/neptune-insurance/index.html"

for source in "$case_source" "$site_source"; do
  [[ -s "$source" ]] || { echo "Missing source: $source" >&2; exit 1; }
done

case "${1:---dry-run}" in
  --dry-run|--help)
    echo "Preview: upload neptune-insurance.html to hireedwardthornton.click/neptune-insurance.html"
    echo "Preview: upload neptune-insurance/index.html to neptune-insurance-690405831841-us-east-1/index.html"
    echo "Preview: invalidate only /neptune-insurance.html and the Neptune / and /index.html paths."
    echo "Run with --apply to publish. No AWS request was made."
    exit 0
    ;;
  --apply) ;;
  *) echo "Usage: bash scripts/publish_notification_pages.sh [--dry-run|--apply]" >&2; exit 2 ;;
esac

for dependency in aws curl cmp; do
  command -v "$dependency" >/dev/null || { echo "Missing command: $dependency" >&2; exit 1; }
done
[[ -s "$portfolio_dir/index.html" ]] || { echo "Existing portfolio not found at $portfolio_dir" >&2; exit 1; }
account="$(aws sts get-caller-identity --query Account --output text --no-cli-pager)"
[[ "$account" == "690405831841" ]] || { echo "Unexpected AWS account: $account" >&2; exit 1; }

bucket_region() {
  local region
  region="$(aws s3api get-bucket-location --bucket "$1" --query LocationConstraint --output text --no-cli-pager)"
  case "$region" in
    None|null|'') region="us-east-1" ;;
    EU) region="eu-west-1" ;;
  esac
  printf '%s' "$region"
}

# Resolve both destinations before uploading either file.
portfolio_region="$(bucket_region hireedwardthornton.click)"
site_region="$(bucket_region neptune-insurance-690405831841-us-east-1)"
backup_dir="$HOME/Neptune-Private-Backups/website-pages-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p "$backup_dir"
if [[ -f "$portfolio_dir/neptune-insurance.html" ]]; then
  cp "$portfolio_dir/neptune-insurance.html" "$backup_dir/portfolio-case-study-before.html"
fi
cp "$case_source" "$portfolio_dir/neptune-insurance.html"
echo "Local backup: $backup_dir"

aws s3 cp "$case_source" s3://hireedwardthornton.click/neptune-insurance.html \
  --region "$portfolio_region" --content-type text/html --cache-control no-cache --no-cli-pager
portfolio_invalidation="$(aws cloudfront create-invalidation --distribution-id E302FX62UIOL47 \
  --paths /neptune-insurance.html --query Invalidation.Id --output text --no-cli-pager)"
echo "Portfolio invalidation: $portfolio_invalidation"
aws cloudfront wait invalidation-completed --distribution-id E302FX62UIOL47 \
  --id "$portfolio_invalidation" --no-cli-pager

aws s3 cp "$site_source" s3://neptune-insurance-690405831841-us-east-1/index.html \
  --region "$site_region" --content-type text/html --cache-control no-cache --no-cli-pager
site_invalidation="$(aws cloudfront create-invalidation --distribution-id E3GSYLGJJFG7RR \
  --paths / /index.html --query Invalidation.Id --output text --no-cli-pager)"
echo "Neptune invalidation: $site_invalidation"
aws cloudfront wait invalidation-completed --distribution-id E3GSYLGJJFG7RR \
  --id "$site_invalidation" --no-cli-pager

curl --fail --silent --show-error --location --max-time 30 --retry 2 \
  https://hireedwardthornton.click/neptune-insurance.html --output "$backup_dir/portfolio-published.html"
curl --fail --silent --show-error --location --max-time 30 --retry 2 \
  https://neptune.hireedwardthornton.click/ --output "$backup_dir/neptune-published.html"
cmp -s "$case_source" "$backup_dir/portfolio-published.html" || { echo "Public portfolio HTML differs from the source." >&2; exit 1; }
cmp -s "$site_source" "$backup_dir/neptune-published.html" || { echo "Public Neptune HTML differs from the source." >&2; exit 1; }
echo "BOTH UPDATED PAGES PUBLISHED AND VERIFIED."
