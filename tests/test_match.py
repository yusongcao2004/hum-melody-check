"""Regression checks for the public match command's score and audio readers."""

from pathlib import Path
import struct
import tempfile
import unittest

from check import SCORE, check_input_error, run


class MatchInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.work = Path(scratch.name)
        made = run("make_tones.py", cls.work)
        made.check_returncode()
        cls.reference = cls.work / "reference.wav"
        cls.xml = SCORE.read_text(encoding="utf-8")

    def test_equivalent_score_pitches(self):
        score = self.work / "flat.musicxml"
        score.write_text(self.xml.replace("<step>E</step>", "<step>F</step><alter>-1.0</alter>"),
                         encoding="utf-8")
        result = run("match.py", score, self.reference)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "PASS,5,10,0.00,0.0")

    def test_bad_score_values(self):
        score = self.work / "bad.musicxml"
        for before, after in (
            ("UTF-8", "unknown-encoding"),
            ("<octave>4", "<octave>-1"),
            ("<octave>4", "<octave>10"),
            ("<octave>4", "<alter>1" + "0" * 308 + "</alter><octave>4"),
            ("<octave>4", "<alter>" + "9" * 400 + "</alter><octave>4"),
            ("<octave>4", "<alter>0.5</alter><octave>4"),
        ):
            with self.subTest(value=after):
                score.write_text(self.xml.replace(before, after), encoding="utf-8")
                check_input_error(score, self.reference)

    def test_chunk_past_end(self):
        audio = self.work / "bad-chunk.wav"
        audio.write_bytes(b"RIFF" + struct.pack("<I", 12) + b"WAVEJUNK" + struct.pack("<I", 100))
        check_input_error(SCORE, audio)

    def test_partial_sample(self):
        audio = self.work / "partial.wav"
        data = bytearray(self.reference.read_bytes())
        # The generated mono PCM fixture has a 44-byte header. Append half a sample
        # and a RIFF padding byte, counting only the sample byte in the data chunk.
        data.extend(b"\0\0")
        struct.pack_into("<I", data, 4, len(data) - 8)
        struct.pack_into("<I", data, 40, len(data) - 44 - 1)
        audio.write_bytes(data)
        check_input_error(SCORE, audio)

    def test_two_byte_pcm_with_lower_precision(self):
        audio = self.work / "lower-precision.wav"
        data = bytearray(self.reference.read_bytes())
        struct.pack_into("<H", data, 34, 12)
        for i in range(44, len(data), 2):
            data[i] &= 0xf0
        audio.write_bytes(data)
        result = run("match.py", SCORE, audio)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split(",")[:3], ["PASS", "5", "10"])
