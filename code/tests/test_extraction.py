"""PDF/PNG text comes from the cache, then the shipped snapshot; a missing tool degrades, never crashes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib
import io
import json
import subprocess
import sys
from contextlib import redirect_stderr
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.evidence_index import EvidenceIndex
from audit.providers import ProviderClient

PNG = b'\x89PNG fixture bytes'


class StubLLM:
    def read_artifact(self, path, manifest, text):
        return []


def make_root(tmp, snapshot=None):
    root = Path(tmp)
    image = root / 'dataset' / 'evidence' / 'images' / 'screen.png'
    image.parent.mkdir(parents=True)
    image.write_bytes(PNG)
    if snapshot is not None:
        (root / 'code' / 'replay').mkdir(parents=True)
        (root / 'code' / 'replay' / 'extracted_text.json').write_text(json.dumps(snapshot))
    inputs = {'system_activity': [], 'evidence_files': [{
        'file_id': 'evidence_01', 'file_path': 'evidence/images/screen.png', 'origin': 'x', 'captured_at': '2026-01-01T00:00:00Z'}]}
    return Config(root=root), inputs


class ExtractionTests(TestCase):
    def test_missing_binary_degrades_without_crashing(self):
        with TemporaryDirectory() as tmp:
            config, inputs = make_root(tmp)
            err = io.StringIO()
            with patch('subprocess.run', side_effect=FileNotFoundError('tesseract')), redirect_stderr(err):
                index = EvidenceIndex(config, inputs, StubLLM())
            self.assertEqual(index.documents['evidence_01'], '')
            self.assertEqual(index.extraction_errors, [{'file_id': 'evidence_01', 'tool': 'tesseract', 'error': 'FileNotFoundError'}])
            self.assertEqual(err.getvalue().count('EVIDENCE TOOL UNAVAILABLE: tesseract'), 1)

    def test_failure_and_timeout_are_degraded_and_warned_once_per_tool(self):
        with TemporaryDirectory() as tmp:
            config, inputs = make_root(tmp)
            index = EvidenceIndex(config, {**inputs, 'evidence_files': []}, StubLLM())
            path = config.dataset / 'evidence' / 'images' / 'screen.png'
            err = io.StringIO()
            failures = [subprocess.CalledProcessError(1, 'tesseract'), subprocess.TimeoutExpired('tesseract', 90)]
            with patch('subprocess.run', side_effect=failures), redirect_stderr(err):
                self.assertEqual(index._extract_text(path, file_id='a'), '')
                self.assertEqual(index._extract_text(path, psm=6, file_id='a'), '')
            self.assertEqual([e['error'] for e in index.extraction_errors], ['CalledProcessError', 'TimeoutExpired'])
            self.assertEqual(err.getvalue().count('WARNING'), 1)

    def test_snapshot_hit_runs_no_subprocess(self):
        digest = hashlib.sha256(PNG).hexdigest()
        with TemporaryDirectory() as tmp:
            config, inputs = make_root(tmp, {digest + '.txt': 'shipped text', digest + '.psm6.txt': 'shipped psm6'})
            with patch('subprocess.run', side_effect=AssertionError('tool must not run')):
                index = EvidenceIndex(config, inputs, StubLLM())
                path = config.dataset / 'evidence' / 'images' / 'screen.png'
                self.assertEqual(index.documents['evidence_01'], 'shipped text')
                self.assertEqual(index._extract_text(path, psm=6), 'shipped psm6')
            self.assertEqual(index.extraction_errors, [])

    def test_local_cache_precedes_snapshot(self):
        digest = hashlib.sha256(PNG).hexdigest()
        with TemporaryDirectory() as tmp:
            config, inputs = make_root(tmp, {digest + '.txt': 'shipped text'})
            cached = config.cache_dir / 'extracted' / (digest + '.txt')
            cached.parent.mkdir(parents=True)
            cached.write_text('local text')
            with patch('subprocess.run', side_effect=AssertionError('tool must not run')):
                index = EvidenceIndex(config, inputs, StubLLM())
            self.assertEqual(index.documents['evidence_01'], 'local text')

    def test_write_report_creates_its_parent_directory(self):
        with TemporaryDirectory() as tmp:
            client = ProviderClient(Config(root=Path(tmp), live=True))
            target = Path(tmp) / 'missing' / 'runs' / 'audit-agent' / 'usage_report.md'
            client.write_report(target)
            self.assertTrue(target.exists())
