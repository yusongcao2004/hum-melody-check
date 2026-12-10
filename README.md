# hum-melody-check

English · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

I use this to check whether a short melody matches a score when I play it in a different key. I wrote a twelve-note score and synthesized four recordings of notes 5 through 10.

## Try the phrase

I tested these commands from the repository root on macOS with a POSIX shell and Python 3.9.6. I use the Python standard library, including its XML parser.

```sh
py=/usr/bin/python3
[ -x "$py" ] || py=python3
takes=$(mktemp -d)
"$py" make_tones.py "$takes"
"$py" match.py original.musicxml "$takes/reference.wav"
"$py" match.py original.musicxml "$takes/up.wav"
"$py" match.py original.musicxml "$takes/down.wav"
```

The original phrase is E4, B4, A4, C5, F4, G4. The three matches print the same start and end notes, counting from 1. The last two columns give the median pitch shift in semitones and the largest absolute interval error in cents. A semitone is 100 cents.

```text
PASS,5,10,0.00,0.0
PASS,5,10,5.00,0.0
PASS,5,10,-4.00,0.0
```

I made one more take in that higher key and sharpened just the fourth note by 80 cents. Run this in the same shell.

```sh
"$py" match.py original.musicxml "$takes/mistuned.wav"
```

It prints `FAIL,5,10,5.00,80.0` and exits with status 1. The messages on standard error show where I went sharp. From note 7 to 8, the melody rises 80 cents too far. From 8 to 9, it falls 80 cents too far. A passing match exits with status 0. An input error exits with status 2.

I can rerun the generator in the same directory. It keeps byte-identical recordings and fills in missing takes. A different file, directory or symbolic link at any of the four output names causes an error with status 2.

## Run the tests

```sh
tests/run.sh
```

I compare the four takes with `expected.csv` and check both signed errors in the mistuned take. The tests also cover a cropped phrase, malformed inputs and output-file conflicts. They use a temporary directory. I can set `PYTHON` to select another interpreter.

## Scope

I split a mono PCM WAV with two bytes per sample at gaps in the sound. I estimate each pitch from upward zero crossings in the middle of the tone. The examples use 16-bit sine waves with 100 ms of silence between notes.

I compare the signed intervals between successive tones with every score fragment of the same length. I choose the fragment with the smallest maximum interval error, breaking ties by the sum of squared errors and then by earliest position. Every interval must be within 35 cents to pass. I apply that limit before rounding the displayed error.

I read a single part and voice from a score-partwise MusicXML file, with whole-semitone pitches and no chords, ties or grace notes. I count pitched notes in written order and skip rests. I ignore rhythm and assume one detected tone per written pitch in the fragment.

I tested synthetic tones. I have not measured accuracy on human humming or noisy recordings.
