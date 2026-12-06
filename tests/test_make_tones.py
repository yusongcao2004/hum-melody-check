from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import unittest


GENERATOR = Path(__file__).resolve().parents[1] / "make_tones.py"


def generate(destination, **kwargs):
    return subprocess.run([sys.executable, str(GENERATOR), str(destination)],
                          capture_output=True, text=True, timeout=30, **kwargs)


class FixtureOutputTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.takes = self.work / "takes [1] & 音"

    def assert_output_error(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("output error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_destination_is_a_file(self):
        self.takes.write_bytes(b"keep")
        self.assert_output_error(generate(self.takes))
        self.assertEqual(self.takes.read_bytes(), b"keep")

    def test_empty_destination_does_not_write_to_current_directory(self):
        result = generate("", cwd=self.work)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("must not be empty", result.stderr)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_conflicting_targets_are_preserved(self):
        target = self.work / "original.wav"
        target.write_bytes(b"keep")
        for kind in ("file", "link", "dangling link", "directory"):
            with self.subTest(kind=kind):
                destination = self.takes / kind
                destination.mkdir(parents=True)
                conflict = destination / "mistuned.wav"
                if kind == "file":
                    conflict.write_bytes(b"keep")
                elif kind == "directory":
                    conflict.mkdir()
                else:
                    conflict.symlink_to(target if kind == "link" else self.work / "missing")
                self.assert_output_error(generate(destination))
                self.assertEqual(list(destination.iterdir()), [conflict])
                self.assertEqual(target.read_bytes(), b"keep")
                if kind == "file":
                    self.assertEqual(conflict.read_bytes(), b"keep")
                if kind.endswith("link"):
                    self.assertTrue(conflict.is_symlink())
                    self.assertFalse((self.work / "missing").exists())

    def test_retry_with_existing_and_missing_takes(self):
        result = generate(self.takes)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = {p.name: p.read_bytes() for p in self.takes.iterdir()}
        (self.takes / "up.wav").unlink()
        result = generate(self.takes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in self.takes.iterdir()}, expected)

    def test_failed_write_leaves_no_truncated_take(self):
        def limit_output_size():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))

        self.assert_output_error(generate(self.takes, preexec_fn=limit_output_size))
        self.assertEqual(list(self.takes.iterdir()), [])
