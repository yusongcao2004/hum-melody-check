"""Exercise the public commands, including their exit codes, in a scratch directory."""

import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave


ROOT = Path(__file__).resolve().parents[1]
SCORE = ROOT / "original.musicxml"


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / script), *map(str, args)],
        capture_output=True, text=True, timeout=30
    )


def check_match(audio, status, start, end, transpose, min_error, max_error):
    result = run("match.py", SCORE, audio)
    if result.returncode != {"PASS": 0, "FAIL": 1}[status]:
        raise ValueError(f"{audio.name}: exit {result.returncode}: {result.stdout} {result.stderr}")
    rows = list(csv.reader(result.stdout.splitlines()))
    if len(rows) != 1 or len(rows[0]) != 5:
        raise ValueError(f"{audio.name}: expected one five-field record, got {rows!r}")
    verdict, first, last, shift, error = rows[0]
    if (verdict, int(first), int(last)) != (status, start, end):
        raise ValueError(f"{audio.name}: unexpected result {rows[0]!r}")
    if not transpose - 0.1 <= float(shift) <= transpose + 0.1:
        raise ValueError(f"{audio.name}: measured transposition {shift}, expected {transpose}")
    if not min_error <= float(error) <= max_error:
        raise ValueError(f"{audio.name}: {error} cents outside [{min_error}, {max_error}]")
    if status == "PASS" and result.stderr:
        raise ValueError(f"{audio.name}: unexpected diagnostic: {result.stderr}")
    return result.stderr.splitlines()


def check_input_error(score, audio):
    result = run("match.py", score, audio)
    if result.returncode != 2 or result.stdout or not result.stderr.strip() or "Traceback" in result.stderr:
        raise ValueError(f"{score.name}, {audio.name}: exit {result.returncode}: {result.stderr}")


def write_wave(destination, rate, frames):
    with wave.open(str(destination), "wb") as target:
        target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        target.writeframes(frames)


def check_runner_path(work):
    # Invoke the shell entry point by a relative path starting with a dash.
    # A tiny stand-in for this file keeps the check from running itself again.
    directory = work / "-release copy" / "tests"
    directory.mkdir(parents=True, exist_ok=True)
    runner = directory / "run.sh"
    shutil.copy(ROOT / "tests" / "run.sh", runner)
    (directory / "check.py").write_text("print('runner reached the test file')\n", encoding="utf-8")
    result = subprocess.run(
        [str(runner.relative_to(work))], cwd=work, env={**os.environ, "PYTHON": sys.executable},
        capture_output=True, text=True, timeout=30
    )
    if result.returncode or result.stdout.strip() != "runner reached the test file":
        raise ValueError(f"runner path with a leading dash: {result.stderr}")


def main(work):
    check_runner_path(work)
    takes = work / "takes"
    made = run("make_tones.py", takes)
    if made.returncode:
        raise ValueError(f"tone synthesis failed: {made.stderr}")
    with (ROOT / "expected.csv").open(newline="") as stream:
        expected = list(csv.DictReader(stream))
    if not expected or {row["file"] for row in expected} != {p.name for p in takes.iterdir()}:
        raise ValueError("the generated files differ from expected.csv")
    for row in expected:
        diagnostics = check_match(
            takes / row["file"], row["status"], int(row["start_note"]), int(row["end_note"]),
            float(row["transpose_semitones"]), float(row["min_error_cents"]),
            float(row["max_error_cents"])
        )
        if row["file"] == "mistuned.wav" and diagnostics != [
            "score notes 7 to 8: interval error +80.0 cents",
            "score notes 8 to 9: interval error -80.0 cents",
        ]:
            raise ValueError(f"unexpected mistuning diagnostics: {diagnostics}")

    reference = takes / "reference.wav"
    with wave.open(str(reference), "rb") as source:
        rate = source.getframerate()
        # Begin in the first inter-note gap. End while the last note is still sounding.
        source.setpos(round(0.46 * rate))
        frames = source.readframes(source.getnframes() - source.tell() - round(0.12 * rate))
    cropped = work / "suffix.wav"
    write_wave(cropped, rate, frames)
    check_match(cropped, "PASS", 6, 10, 0, 0, 10)

    silence = work / "silence.wav"
    write_wave(silence, rate, bytes(2 * rate))
    check_input_error(SCORE, silence)
    broken = work / "broken.musicxml"
    broken.write_text("<score-partwise>", encoding="utf-8")
    check_input_error(broken, reference)
    print(f"PASS: {len(expected)} fixtures, cropped phrase, silence, invalid score, runner path")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            main(Path(sys.argv[1]).resolve())
        else:
            with tempfile.TemporaryDirectory(prefix="melody check ") as scratch:
                main(Path(scratch).resolve())
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        sys.exit("FAIL: " + " ".join(str(exc).splitlines()))
    suite = unittest.defaultTestLoader.loadTestsFromNames(["test_match", "test_make_tones"])
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        sys.exit(1)
