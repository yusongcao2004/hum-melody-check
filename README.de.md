# hum-melody-check

[English](README.md) · [简体中文](README.zh-CN.md) · Deutsch

Damit prüfe ich, ob eine kurze Melodie zu einer Partitur passt, wenn ich sie in einer anderen Tonart spiele. Ich habe eine Partitur mit zwölf Noten geschrieben und vier Aufnahmen der Noten 5 bis 10 synthetisiert.

## Die Phrase ausprobieren

Diese Befehle habe ich im Wurzelverzeichnis des Repositorys auf macOS mit einer POSIX-Shell und Python 3.9.6 getestet. Ich nutze die Python-Standardbibliothek, einschließlich ihres XML-Parsers.

```sh
py=/usr/bin/python3
[ -x "$py" ] || py=python3
takes=$(mktemp -d)
"$py" make_tones.py "$takes"
"$py" match.py original.musicxml "$takes/reference.wav"
"$py" match.py original.musicxml "$takes/up.wav"
"$py" match.py original.musicxml "$takes/down.wav"
```

Die ursprüngliche Phrase ist E4, B4, A4, C5, F4, G4. Die drei Treffer geben dieselbe Start- und Endnote aus, gezählt ab 1. Die letzten beiden Spalten enthalten die mediane Tonhöhenverschiebung in Halbtönen und den größten absoluten Intervallfehler in Cent. Ein Halbton sind 100 Cent.

```text
PASS,5,10,0.00,0.0
PASS,5,10,5.00,0.0
PASS,5,10,-4.00,0.0
```

Ich habe eine weitere Aufnahme in der höheren Tonart gemacht und nur die vierte Note um 80 Cent erhöht. In derselben Shell ausführen:

```sh
"$py" match.py original.musicxml "$takes/mistuned.wav"
```

Es gibt `FAIL,5,10,5.00,80.0` aus und endet mit Status 1. Die Meldungen auf Standard Error zeigen, wo ich zu hoch lag. Von Note 7 zu 8 steigt die Melodie 80 Cent zu weit. Von 8 zu 9 fällt sie 80 Cent zu weit. Ein erfolgreicher Treffer endet mit Status 0. Ein Eingabefehler endet mit Status 2.

Ich kann den Generator im selben Verzeichnis erneut ausführen. Byte-identische Aufnahmen behält er bei und ergänzt fehlende Aufnahmen. Liegt unter einem der vier Ausgabenamen eine andere Datei, ein Verzeichnis oder ein symbolischer Link, gibt es einen Fehler mit Status 2.

## Die Tests ausführen

```sh
tests/run.sh
```

Ich vergleiche die vier Aufnahmen mit `expected.csv` und prüfe beide vorzeichenbehafteten Fehler in der verstimmten Aufnahme. Die Tests decken außerdem eine abgeschnittene Phrase, fehlerhafte Eingaben und Konflikte mit Ausgabedateien ab. Sie nutzen ein temporäres Verzeichnis. Mit `PYTHON` lässt sich ein anderer Interpreter wählen.

## Umfang

Ich zerlege ein Mono-PCM-WAV mit zwei Bytes pro Sample an den Pausen im Klang. Jede Tonhöhe schätze ich aus den aufwärts gerichteten Nulldurchgängen in der Mitte des Tons. Die Beispiele verwenden 16-Bit-Sinuswellen mit 100 ms Stille zwischen den Noten.

Ich vergleiche die vorzeichenbehafteten Intervalle zwischen aufeinanderfolgenden Tönen mit jedem gleich langen Ausschnitt der Partitur. Ich wähle den Ausschnitt mit dem kleinsten maximalen Intervallfehler; bei Gleichstand entscheidet die Summe der quadrierten Fehler und danach die früheste Position. Jedes Intervall muss innerhalb von 35 Cent liegen, damit es besteht. Diese Grenze wende ich vor dem Runden des angezeigten Fehlers an.

Ich lese eine einzelne Stimme (part und voice) aus einer score-partwise-MusicXML-Datei, mit ganzzahligen Halbton-Tonhöhen und ohne Akkorde, Haltebögen oder Vorschläge. Ich zähle Noten mit Tonhöhe in notierter Reihenfolge und überspringe Pausen. Den Rhythmus ignoriere ich und nehme an, dass jeder notierten Tonhöhe im Ausschnitt genau ein erkannter Ton entspricht.

Ich habe synthetische Töne getestet. Die Genauigkeit bei menschlichem Summen oder verrauschten Aufnahmen habe ich nicht gemessen.
