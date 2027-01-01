import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'preflight_check.py'
MARKER = 'synthetic-private-detail'


class PreflightOutputTest(unittest.TestCase):
    def invoke(self, *flags, missing=False):
        with tempfile.TemporaryDirectory() as home:
            target = Path(home) / MARKER / 'config.json'
            if not missing:
                target.parent.mkdir()
                target.write_text('{}')
                target.with_suffix('.json.backup-01').touch()
            return subprocess.run(
                [sys.executable, str(SCRIPT), '--target', str(target),
                 '--change', MARKER, '--reason', MARKER, '--success', MARKER,
                 '--smoke-test', MARKER, '--rollback', MARKER, '--risk', 'high', *flags],
                env={**os.environ, 'HOME': home}, capture_output=True, text=True,
            )

    def test_sensitive_output(self):
        for as_json in (False, True):
            for allowed in (False, True):
                with self.subTest(as_json=as_json, allowed=allowed):
                    flags = ['--secrets-involved']
                    if allowed:
                        flags.append('--allow-plaintext-secrets')
                    if as_json:
                        flags.append('--json')
                    proc = self.invoke(*flags)
                    self.assertEqual(proc.returncode, 0 if allowed else 2)
                    self.assertNotIn(MARKER, proc.stdout + proc.stderr)
                    if as_json:
                        report = json.loads(proc.stdout)
                        self.assertEqual(report['ok'], allowed)
                        self.assertEqual(report['next'], 'proceed' if allowed else 'stop')
                        self.assertEqual([c['name'] for c in report['failures']],
                                         [] if allowed else ['plaintext_secret_acknowledged'])

    def test_missing_directory_fails_without_disclosing_path(self):
        proc = self.invoke('--secrets-involved', '--allow-plaintext-secrets', '--json', missing=True)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn(MARKER, proc.stdout + proc.stderr)
        self.assertFalse(json.loads(proc.stdout)['ok'])

    def test_regular_details_are_preserved(self):
        proc = self.invoke('--json')
        self.assertEqual(proc.returncode, 0)
        report = json.loads(proc.stdout)
        self.assertIn(MARKER, report['target'])
        self.assertEqual(report['checks'][1]['detail'], MARKER)
