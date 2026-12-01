"""Exercise the real bash publisher with fake AWS/curl executables."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).parents[2]

AWS = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args=sys.argv[1:]
with open(os.environ['AWS_CALL_LOG'],'a') as log: log.write(json.dumps(args)+'\n')
mode=os.environ.get('FAKE_FAILURE','')
if args[:2]==['sts','get-caller-identity']:
    print('000000000000' if mode=='account' else '690405831841')
elif args[:2]==['s3api','get-bucket-location']:
    if mode=='location':sys.exit(9)
    print('None')
elif args[:2]==['s3','cp']:
    assert len(args)>3 and args[3] in [
        's3://hireedwardthornton.click/neptune-insurance.html',
        's3://neptune-insurance-690405831841-us-east-1/index.html']
    if mode=='upload':sys.exit(7)
elif args[:2]==['cloudfront','create-invalidation']:
    if mode=='invalidation':sys.exit(8)
    print('example-invalidation')
elif args[:3]==['cloudfront','wait','invalidation-completed']:
    if mode=='wait':sys.exit(6)
else:sys.exit(99)
'''

CURL = r'''#!/usr/bin/env python3
import os, shutil, sys
from pathlib import Path
args=sys.argv[1:]
target=Path(args[args.index('--output')+1])
root=Path(os.environ['FIXTURE_REPO'])
source=root/('neptune-insurance.html' if 'https://hireedwardthornton.click/neptune-insurance.html' in args else 'neptune-insurance/index.html')
shutil.copyfile(source,target)
if os.environ.get('FAKE_FAILURE')=='verification':target.write_text('old cached HTML')
'''


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "neptune-insurance").mkdir()
        shutil.copyfile(REPO / "scripts/publish_notification_pages.sh", self.repo / "scripts/publish_notification_pages.sh")
        (self.repo / "neptune-insurance.html").write_text("new portfolio case study\n")
        (self.repo / "neptune-insurance/index.html").write_text("new Neptune FAQ\n")
        self.home = self.root / "home"
        (self.home / "hireedward").mkdir(parents=True)
        (self.home / "hireedward/index.html").write_text("existing personal homepage\n")
        (self.home / "hireedward/neptune-insurance.html").write_text("previous local case study\n")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name, text in {"aws": AWS, "curl": CURL}.items():
            path = self.bin / name
            path.write_text(text)
            path.chmod(0o755)
        self.log = self.root / "calls.jsonl"
        self.env = {**os.environ, "HOME": str(self.home), "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                    "AWS_CALL_LOG": str(self.log), "FIXTURE_REPO": str(self.repo)}

    def run_publisher(self, failure="", apply=True):
        command = ["bash", str(self.repo / "scripts/publish_notification_pages.sh")]
        if apply:
            command.append("--apply")
        result = subprocess.run(command, cwd=self.root, env={**self.env, "FAKE_FAILURE": failure}, text=True, capture_output=True)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return result, calls

    def test_preview_makes_no_aws_calls(self):
        result, calls = self.run_publisher(apply=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_success_from_unrelated_working_directory(self):
        result, calls = self.run_publisher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("BOTH UPDATED PAGES PUBLISHED AND VERIFIED.", result.stdout)
        uploads = [call for call in calls if call[:2] == ["s3", "cp"]]
        self.assertEqual(len(uploads), 2)
        self.assertTrue(all(Path(call[2]).is_absolute() for call in uploads))
        self.assertEqual((self.home / "hireedward/index.html").read_text(), "existing personal homepage\n")
        self.assertFalse(any("sync" in call or "--delete" in call for call in calls))
        self.assertEqual(len([c for c in calls if c[:3] == ["cloudfront", "wait", "invalidation-completed"]]), 2)

    def test_wrong_account_stops_before_upload(self):
        result, calls = self.run_publisher("account")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 1)

    def test_location_denial_stops_before_upload(self):
        result, calls = self.run_publisher("location")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(c[:2] == ["s3", "cp"] for c in calls))

    def test_upload_denial_stops_before_invalidation(self):
        result, calls = self.run_publisher("upload")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(c[0] == "cloudfront" for c in calls))
        self.assertNotIn("BOTH UPDATED PAGES PUBLISHED AND VERIFIED.", result.stdout)

    def test_invalidation_denial_stops_before_second_page(self):
        result, calls = self.run_publisher("invalidation")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len([c for c in calls if c[:2] == ["s3", "cp"]]), 1)
        self.assertNotIn("BOTH UPDATED PAGES PUBLISHED AND VERIFIED.", result.stdout)

    def test_wait_denial_does_not_report_completion(self):
        result, _ = self.run_publisher("wait")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("BOTH UPDATED PAGES PUBLISHED AND VERIFIED.", result.stdout)

    def test_stale_public_page_does_not_report_completion(self):
        result, _ = self.run_publisher("verification")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("BOTH UPDATED PAGES PUBLISHED AND VERIFIED.", result.stdout)

    def test_missing_source_stops_before_any_aws_call(self):
        (self.repo / "neptune-insurance/index.html").unlink()
        result, calls = self.run_publisher()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
