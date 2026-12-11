# GymFlow – Webanwendung für ein Fitnessstudio

Projekt im Modul «Webbasierte Anwendungen» (FHNW, HS 2026).
Mitglieder-, Kurs- und Buchungsverwaltung mit Schichtenarchitektur:
HTML/CSS/JS (jQuery) → REST (FastAPI) → Business Layer → Persistenz (SQLAlchemy, MySQL oder SQLite).

Die Projektbeschreibung (Szenario, Datenmodell mit ER-Diagramm, Funktionen pro Schicht, Reflexion,
Quellen und Hilfsmittel, Eigenständigkeitserklärung) liegt der Abgabe als PDF bei: `GymFlow_Projektbeschreibung.pdf`
im Hauptordner, neben diesem README.

## Projektstruktur

```
main.py                 Einstiegspunkt (startet Server, bindet API + static ein)
app/web/                Web/REST Service Layer (FastAPI-Endpoints, Messages)
app/business/           Business Service Layer (Geschäftslogik, DTOs)
app/persistence/        Persistence Layer (SQLAlchemy-Entitäten, DB-Zugriff)
static/                 Präsentationsschicht (HTML, CSS, JavaScript/jQuery)
tests/                  pytest-Tests für die Geschäftsregeln GR-1 bis GR-8
docs/                   ER-Diagramm (Draw.io-Quelldatei)
```

## Lokal starten

Voraussetzung: **Python 3.12 oder neuer** (prüfen mit `python3 --version`).

1. Virtual Environment erstellen: `python -m venv .venv` (auf dem Mac oft `python3 -m venv .venv`)
2. Aktivieren:
   - macOS/Linux: `source .venv/bin/activate`
   - Windows: `.venv\Scripts\activate`
3. Abhängigkeiten installieren: `pip install -r requirements.txt`
4. Datenbank wählen (siehe unten). Ohne weitere Einstellung läuft die App mit SQLite.
5. Starten: `python main.py`
6. Im Browser öffnen: http://localhost:8000 (API-Doku: http://localhost:8000/docs)

Beim ersten Start werden die Tabellen angelegt und Testdaten eingefügt (4 Mitglieder, 5 Kurse, 11 Buchungen; darunter ein vergangener Kurs, eine stornierte Buchung und ein voller Kurs, siehe `app/persistence/testdaten.py`).

## Datenbank: SQLite oder MySQL

Welche Datenbank verwendet wird, bestimmt die Umgebungsvariable `DATABASE_URL` in der Datei `.env`
(Vorlage: `.env.example`). Der Code ist für beide derselbe.

**SQLite (Standard, keine Installation nötig):** Ohne `.env` legt die App die Datei `gymflow.db` im
Projektordner an. Zum Zurücksetzen `gymflow.db` löschen und neu starten.

**MySQL (wie im Unterricht, Treiber `pymysql`):**

1. MySQL Server installieren und starten (z. B. MySQL Community Server, verwaltet mit MySQL Workbench).
2. Als `root` Datenbank und Benutzer anlegen (Passwort nur aus Buchstaben, Zahlen und `-`):
   ```sql
   CREATE DATABASE gymflow CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'gymflow'@'localhost' IDENTIFIED BY 'passwort';
   GRANT ALL PRIVILEGES ON gymflow.* TO 'gymflow'@'localhost';
   ```
3. `.env.example` nach `.env` kopieren, die SQLite-Zeile mit `#` auskommentieren und die MySQL-Zeile
   mit demselben Passwort aktivieren:
   ```
   DATABASE_URL=mysql+pymysql://gymflow:passwort@localhost:3306/gymflow
   ```
4. `python main.py` starten: Tabellen und Testdaten werden in MySQL angelegt.

Zum Zurücksetzen in MySQL `DROP DATABASE gymflow;` und `CREATE DATABASE gymflow …` (Schritt 2, erste Zeile) ausführen und neu starten.

Häufige Fehler: `Access denied for user 'gymflow'` → Passwort in `.env` und in MySQL stimmen nicht überein.
`Can't connect to MySQL server` → MySQL Server läuft nicht.

In VS Code danach mit `Cmd/Ctrl+Shift+P` → «Python: Select Interpreter» die `.venv` auswählen.

## Tests ausführen

Die Geschäftsregeln GR-1 bis GR-8 sind mit pytest-Tests abgesichert (Ordner `tests/`).
Jeder Test verwendet eine eigene Datenbank im Arbeitsspeicher; MySQL ist dafür nicht nötig.

```bash
pytest
```

## Zusammenarbeit mit Git

```bash
git pull                      # vor dem Arbeiten immer aktuellen Stand holen
git checkout -b feature/kurse # eigener Branch pro Aufgabe
git add . && git commit -m "Kurs-Endpoints ergänzt"
git push -u origin feature/kurse   # danach Pull Request auf GitHub
```

Zugangsdaten zur Datenbank gehören in eine eigene `.env` (Vorlage: `.env.example`) und werden nicht committed.
