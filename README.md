# Datalib – Datenverwaltung im Browser

Datalib speichert strukturierte Datensätze (zum Beispiel Kunden, Projekte oder
Inventar) in einer lokalen SQLite-Datenbank. Man startet es mit **einem
Befehl**. Danach öffnet sich eine Weboberfläche im Browser, und Kollegen im
selben Netzwerk können sich mit einem **Login-Code** anmelden.

**Proprietäres Projekt:** Diese Anleitung richtet sich an die Inhaber des
Projekts und an Personen mit der nach der [LICENSE](LICENSE) erforderlichen
Erlaubnis. Diese README erteilt keine Erlaubnis zur Nutzung oder Weitergabe.

## Schnellstart

Voraussetzung ist **Python 3.10 oder neuer**
([python.org/downloads](https://www.python.org/downloads/)). Beim ersten Start
wird außerdem eine Internetverbindung gebraucht, um die Pakete herunterzuladen.

| System | Start |
| --- | --- |
| Windows | `start.bat` doppelklicken, oder im Terminal `py start.py` |
| macOS / Linux | `./start.sh`, oder `python3 start.py` |

Beim **ersten Start** richtet Datalib automatisch eine eigene Python-Umgebung
(`.venv`) ein und lädt die festgelegten Paketversionen aus
[requirements.txt](requirements.txt) herunter. Das dauert einmalig etwa 10 bis
60 Sekunden. Spätere Starts gehen sofort.

Danach erscheint im Terminal:

```text
================================================================
  DATALIB - Datenverwaltung laeuft
================================================================

  LOGIN-CODE:   K7P2-Q9XM

  Auf diesem Rechner:   http://localhost:8765
  Fuer Kollegen im Netzwerk:
                        http://192.168.1.20:8765
...
```

- **Auf dem eigenen Rechner** öffnet sich der Browser automatisch, und man ist
  sofort angemeldet.
- **Kollegen** öffnen die angezeigte Netzwerk-Adresse und melden sich mit ihrem
  Namen und dem Login-Code an.
- **Beenden:** `Strg+C` (macOS: `Ctrl+C`) im Terminal-Fenster.

Bei jedem Start gibt es einen neuen Login-Code. Alle bisherigen Anmeldungen
enden dann.

## Funktionen

- **Sammlungen** (z. B. „Kunden“) mit Anzahl der Einträge und Suche.
- **Datensätze** anlegen, bearbeiten und löschen. Der Editor hat Felder mit
  Typen (Text, Zahl, Ja/Nein, Leer, Liste/Objekt) oder einen JSON-Modus.
- **Suche** über IDs und Inhalte, mit Seiten zu je 50 Einträgen.
- **Gleichzeitiges Arbeiten:** Hat jemand einen Datensatz geändert, während du
  ihn bearbeitest, wird nichts überschrieben. Datalib zeigt den aktuellen Stand
  und du speicherst erneut.
- **Import und Export** als JSON oder CSV (CSV ist für Excel geeignet und gegen
  Formel-Einschleusung geschützt).
- **Aktivitätsprotokoll:** wer wann was angelegt, geändert, gelöscht,
  importiert oder exportiert hat.
- Die Ansicht aktualisiert sich alle 10 Sekunden selbst. Oben steht, wer gerade
  ebenfalls online ist.

Die Regeln für Datensätze sind dieselben wie in der Python-Bibliothek: Eine ID
ist innerhalb ihrer Sammlung eindeutig, und ein Datensatz ist ein JSON-Objekt.
Siehe [DATA_MANAGEMENT.md](DATA_MANAGEMENT.md).

## Optionen

Alle Optionen gehen an `start.py`, `start.bat` und `start.sh`:

| Option | Umgebungsvariable | Wirkung |
| --- | --- | --- |
| `--port 9000` | `DATALIB_PORT` | Anderer Port (Standard 8765; ist er belegt, wird der nächste freie genommen). |
| `--local` | `DATALIB_LOCAL=1` | Nur von diesem Rechner erreichbar, nicht aus dem Netzwerk. |
| `--code ABCD-2345` | `DATALIB_ACCESS_CODE` | Fester Login-Code statt eines neuen bei jedem Start (mindestens 6 Zeichen). |
| `--data-dir PFAD` | `DATALIB_DATA_DIR` | Ordner für Datenbank, Sicherungen und Logs (Standard `./data`). |
| `--no-browser` | `DATALIB_NO_BROWSER=1` | Browser nicht automatisch öffnen (z. B. auf einem Server). |

`python start.py --help` zeigt alle Optionen.

## Daten, Sicherungen und Logs

Alles liegt im Ordner `data/` neben `start.py`:

- `data/datalib.db`: die Datenbank.
- `data/backups/`: Bei jedem Start wird automatisch eine Sicherung angelegt.
  Die 20 neuesten werden behalten. Zum Wiederherstellen Datalib beenden und
  eine Sicherung als `data/datalib.db` zurückkopieren.
- `data/logs/datalib.log`: Anmeldungen, Fehlversuche und Server-Ereignisse.

Der Ordner `data/` ist per `.gitignore` von Git ausgeschlossen. Committe keine
Datenbanken mit personenbezogenen Daten.

## Sicherheit

- Ohne gültigen Login-Code ist nichts erreichbar außer einer Statusseite
  (`/api/health`).
- Nach 5 falschen Codes wird die jeweilige Adresse für 5 Minuten gesperrt.
- Die Anmeldung läuft über ein Cookie, das für Skripte unzugänglich ist
  (HttpOnly, SameSite=Strict). Anfragen von fremden Webseiten werden
  abgewiesen. Inhalte werden nie als HTML ausgeführt.
- Die Verbindung im Netzwerk ist **unverschlüsselt (HTTP)**. Nutze Datalib
  daher nur in vertrauenswürdigen Netzen (Firmen-LAN, VPN) und nicht in
  offenen WLANs. Wer im selben Netz mitschneidet, könnte den Code sehen.
- Wer den Code hat, darf alles lesen und ändern. Es gibt keine
  unterschiedlichen Rechte pro Person.

## Fehlerbehebung

- **Kollegen können nicht verbinden:** In der Firewall des startenden Rechners
  Python bzw. den Port erlauben. Unter Windows fragt die Firewall beim ersten
  Start meist selbst nach; dann „Private Netzwerke“ zulassen. Beide Rechner
  müssen im selben Netzwerk sein.
- **„Python-Umgebung konnte nicht erstellt werden“ (Linux):**
  `sudo apt install python3-venv` (bzw. das in der Meldung genannte Paket),
  dann erneut starten.
- **Pakete werden nicht geladen (Firmen-Proxy):** Die Umgebungsvariablen
  `HTTPS_PROXY` und `HTTP_PROXY` setzen und erneut starten.
- **Neu installieren:** Den Ordner `.venv` löschen und neu starten. Die Daten in
  `data/` bleiben dabei erhalten.
- **„Zu viele falsche Versuche“:** 5 Minuten warten oder Datalib neu starten.

## Python-Bibliothek und Demo

Die Bibliothek funktioniert weiterhin ohne Weboberfläche und ohne zusätzliche
Pakete:

```python
from datalib import DataStore

with DataStore("inventory.db") as db:
    db.create("items", "001", {"name": "Notebook", "quantity": 3})
    print(db.get("items", "001"))
    db.update("items", "001", {"name": "Notebook", "quantity": 5})
    print(db.list_records("items"))
    db.delete("items", "001")
```

Die Terminal-Demo mit Beispieldaten: `python -m datalib`.

## Tests

```sh
python -m unittest discover -s tests -v
```

Ohne die Web-Pakete laufen nur die Bibliothekstests, die Web-Tests werden
übersprungen. Alle Tests, mit der von `start.py` angelegten Umgebung:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
```

Unter Windows heißt der Pfad `.venv\Scripts\python`.

## Projektstruktur

- [start.py](start.py), `start.bat`, `start.sh`: Start mit einem Befehl.
- [datalib/storage.py](datalib/storage.py): SQLite-Speicher.
- [datalib/web/](datalib/web/): Webserver, Login-Code und Oberfläche.
- [datalib/__main__.py](datalib/__main__.py): Terminal-Demo.
- [tests/](tests/): automatische Tests.
- [requirements.txt](requirements.txt): feste Paketversionen der Weboberfläche.
- [DATA_MANAGEMENT.md](DATA_MANAGEMENT.md): API und Datenregeln.
- [LICENSE](LICENSE): proprietäre Lizenz.
