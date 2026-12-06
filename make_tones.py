"""Synthesize four takes of the six-note phrase in the example score."""

import argparse
import io
import math
from pathlib import Path
import struct
import wave


SAMPLE_RATE = 16000
# The fixture has its own note list so a score edit cannot silently retune it.
PHRASE = (64, 71, 69, 72, 65, 67)
NOTE_SECONDS = (0.32, 0.28, 0.28, 0.40, 0.32, 0.36)


def tone(note, duration):
    frequency = 440.0 * 2.0 ** ((note - 69) / 12.0)
    sample_count = round(duration * SAMPLE_RATE)
    fade_samples = round(0.012 * SAMPLE_RATE)
    audio = bytearray(sample_count * 2)
    for i in range(sample_count):
        envelope = min(1.0, i / fade_samples, (sample_count - 1 - i) / fade_samples)
        phase = 2.0 * math.pi * frequency * i / SAMPLE_RATE
        sample = round(14000 * envelope * math.sin(phase))
        struct.pack_into("<h", audio, 2 * i, sample)
    return audio


def render_take(transposition, fourth_note_cents=0):
    gap = bytes(2 * round(0.10 * SAMPLE_RATE))
    audio = io.BytesIO()
    with wave.open(audio, "wb") as track:
        track.setnchannels(1)
        track.setsampwidth(2)
        track.setframerate(SAMPLE_RATE)
        track.writeframesraw(gap)
        for i, (note, duration) in enumerate(zip(PHRASE, NOTE_SECONDS)):
            pitch = note + transposition
            if i == 3:
                pitch += fourth_note_cents / 100.0
            track.writeframesraw(tone(pitch, duration))
            track.writeframesraw(gap)
    return audio.getvalue()


def check_existing(path, audio):
    if not path.is_symlink() and path.is_file():
        with path.open("rb") as stream:
            if stream.read(len(audio) + 1) == audio:
                return
    raise ValueError(f"another file or link already occupies {path}")


def make_takes(destination):
    destination.mkdir(parents=True, exist_ok=True)
    takes = (("reference.wav", 0, 0), ("up.wav", 5, 0),
             ("down.wav", -4, 0), ("mistuned.wav", 5, 80))
    pending = {}
    for name, shift, cents in takes:
        path = destination / name
        audio = render_take(shift, cents)
        if path.exists() or path.is_symlink():
            check_existing(path, audio)
        else:
            pending[path] = audio

    for path, audio in pending.items():
        try:
            output = path.open("xb")
        except FileExistsError:
            check_existing(path, audio)
            continue
        try:
            with output:
                output.write(audio)
        except BaseException:
            path.unlink(missing_ok=True)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", help="directory for the four WAV files")
    destination = parser.parse_args().output_dir
    if not destination:
        parser.error("output_dir must not be empty")
    try:
        make_takes(Path(destination))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"output error: {exc}\n")
    print("Ready: reference.wav, up.wav, down.wav and mistuned.wav")


if __name__ == "__main__":
    main()
