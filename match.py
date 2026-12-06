"""Find a short phrase of separated tones in a single-part MusicXML score."""

import argparse
import csv
from decimal import Decimal
import math
import re
import statistics
import struct
import sys
import wave
import xml.etree.ElementTree as ET


PITCH_CLASS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
TOLERANCE_CENTS = 35


def read_score(path):
    try:
        root = ET.parse(path).getroot()
    except LookupError as exc:
        raise ValueError(f"unsupported XML encoding: {exc}") from exc
    parts = root.findall("part")
    if root.tag != "score-partwise" or len(parts) != 1:
        raise ValueError("expected a single-part score-partwise MusicXML file")
    pitches = []
    voices = set()
    for measure in parts[0].findall("measure"):
        if measure.find("backup") is not None:
            raise ValueError("overlapping score voices are unsupported")
        for note in measure.findall("note"):
            if any(note.find(tag) is not None for tag in ("chord", "tie", "grace")):
                raise ValueError("chords, ties and grace notes are unsupported")
            voices.add(note.findtext("voice", "1"))
            if len(voices) > 1:
                raise ValueError("expected one score voice")
            if note.find("rest") is not None:
                continue
            step = note.findtext("pitch/step")
            if step not in PITCH_CLASS:
                raise ValueError("expected a pitched note with a step from A to G")
            octave = int(note.findtext("pitch/octave", ""))
            if not 0 <= octave <= 9:
                raise ValueError("expected a MusicXML octave from 0 to 9")
            alter = note.findtext("pitch/alter", "0").strip()
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.0*)?|\.0+)", alter):
                raise ValueError("expected a whole-semitone pitch alteration")
            pitches.append(12 * (octave + 1) + PITCH_CLASS[step] + int(Decimal(alter)))
    if len(pitches) < 2:
        raise ValueError("the score needs at least two pitched notes")
    return pitches


def segment_pitch(samples, rate):
    if len(samples) < 0.06 * rate:
        raise ValueError("a tone is shorter than 60 ms")
    # In the middle half, the attack and release have little influence.
    trim = len(samples) // 4
    crossings = []
    for i in range(trim + 1, len(samples) - trim):
        left, right = samples[i - 1], samples[i]
        if left <= 0 < right:
            crossings.append(i - 1 - left / (right - left))
    if len(crossings) < 3:
        raise ValueError("a tone has too few complete cycles to measure")
    hz = rate * (len(crossings) - 1) / (crossings[-1] - crossings[0])
    return 69 + 12 * math.log2(hz / 440)


def read_tones(path):
    try:
        wav = wave.open(str(path), "rb")
    except RuntimeError as exc:
        # Some wave versions raise RuntimeError when a chunk extends past its container.
        raise ValueError("invalid WAV chunk size") from exc
    with wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getcomptype()) != (1, 2, "NONE"):
            raise ValueError("expected mono PCM WAV with two bytes per sample")
        rate = wav.getframerate()
        count = wav.getnframes()
        # The reported count rounds down if the data ends halfway through a sample.
        raw = wav.readframes(count + 1)
    if not rate or len(raw) != count * 2:
        raise ValueError("invalid sample rate or incomplete PCM data")
    samples = [value for (value,) in struct.iter_unpack("<h", raw)]
    width = max(1, round(rate * 0.010))
    powers = []
    for i in range(0, len(samples), width):
        block = samples[i:i + width]
        powers.append(sum(s * s for s in block) / len(block))
    # The power threshold corresponds to 5% of the loudest block's RMS.
    gate = max(powers, default=0) * 0.05 ** 2
    pitches = []
    start = None
    for block_index, power in enumerate(powers + [0]):
        if power > gate and start is None:
            start = block_index * width
        elif power <= gate and start is not None:
            pitches.append(segment_pitch(samples[start:block_index * width], rate))
            start = None
    if len(pitches) < 2:
        raise ValueError("the clip needs at least two tones separated by silence")
    return pitches


def intervals(pitches):
    return [100 * (b - a) for a, b in zip(pitches, pitches[1:])]


def best_match(score, tones):
    if len(tones) > len(score):
        raise ValueError("the clip has more notes than the score")
    heard = intervals(tones)
    written = intervals(score)
    best_key = None
    for start in range(len(score) - len(tones) + 1):
        errors = [value - written[start + i] for i, value in enumerate(heard)]
        key = (max(abs(e) for e in errors), sum(e * e for e in errors))
        if best_key is None or key < best_key:
            best_key = key
            best_start, best_errors = start, errors
    offsets = [tone - score[best_start + i] for i, tone in enumerate(tones)]
    shift = statistics.median(offsets)
    if not math.isfinite(shift):
        raise ValueError("pitch shift exceeds the supported numeric range")
    return best_start, shift, best_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("score", help="single-voice MusicXML score")
    parser.add_argument("wav", help="separated tones in a mono PCM WAV with two bytes per sample")
    args = parser.parse_args()
    try:
        score = read_score(args.score)
        tones = read_tones(args.wav)
        start, shift, errors = best_match(score, tones)
    except ImportError:
        print("Python's XML parser is unavailable. Use an interpreter with working pyexpat.",
              file=sys.stderr)
        return 2
    except (OSError, EOFError, ValueError, OverflowError, ET.ParseError, wave.Error, struct.error) as exc:
        print("input error:", str(exc) or "incomplete input", file=sys.stderr)
        return 2

    worst = max(abs(e) for e in errors)
    passed = worst <= TOLERANCE_CENTS
    csv.writer(sys.stdout, lineterminator="\n").writerow(
        ["PASS" if passed else "FAIL", start + 1, start + len(tones),
         f"{shift:.2f}", f"{worst:.1f}"]
    )
    for i, error in enumerate(errors):
        if abs(error) > TOLERANCE_CENTS:
            print(f"score notes {start + i + 1} to {start + i + 2}: "
                  f"interval error {error:+.1f} cents", file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
