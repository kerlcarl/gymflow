"""REST-Endpoints der Anwendung (Web/REST Service Layer).

Aufgaben dieser Schicht:
- HTTP-Anfragen entgegennehmen und JSON-Messages validieren (siehe messages.py)
- passenden Business Service aufrufen (Injection über FastAPI ``Depends``)
- Ergebnis bzw. fachliche Fehler in HTTP-Antworten übersetzen (201, 404, 409 ...)

Keine Geschäftslogik und keine Datenbankzugriffe in dieser Datei!

Endpunkte (siehe Projektbeschreibung, Tabelle 3):
    /api/mitglieder, /api/kurse, /api/buchungen
Alle Endpunkte mit Beschreibung zeigt FastAPI unter http://localhost:8000/docs.

======================================================================
WEGWEISER: Was passiert im Code, wenn man im Browser klickt?
======================================================================
Jeder Klick, der Daten braucht, läuft durch alle vier Schichten:

  1 Präsentation  static/index.html (Button)
                  -> static/js/<bereich>.js (Funktion, die den Klick behandelt)
                  -> static/js/api.js (AJAX-Aufruf mit jQuery)
  2 Service Layer app/web/api.py (Endpunkt, diese Datei)
                  -> app/web/messages.py (Request/Response als JSON, Prüfung 422)
  3 Business      app/business/services.py (Geschäftsregeln GR-1 bis GR-8)
                  -> app/business/dtos.py, app/business/exceptions.py
  4 Persistenz    app/persistence/repositories.py (Abfragen)
                  -> app/persistence/entities.py (Tabellen) -> MySQL / SQLite
  Zurück          DTO -> Response (JSON) -> .done(...) im JavaScript
  Bei Fehler      Exception im Business Layer -> fehlerbehandlung_einrichten
                  (unten in dieser Datei) -> 404/400/409 -> .fail(zeigeFehler)
                  in static/js/allgemein.js -> Meldung unten rechts

Die Pfade im Detail stehen an jeder Stelle im Code beim Suchwort KLICKPFAD.

Button (Bereich)            JS-Funktion           HTTP-Anfrage                         Endpunkt hier           Business (services.py)
--------------------------  --------------------  -----------------------------------  ----------------------  ----------------------------
Tab «Mitglieder», Suche     ladeMitglieder        GET    /api/mitglieder?suche=        mitglieder_auflisten    MitgliedService.alle
Speichern (Mitglied, neu)   speichereMitglied     POST   /api/mitglieder               mitglied_erfassen       MitgliedService.erstellen
Speichern (Mitglied, alt)   speichereMitglied     PUT    /api/mitglieder/{id}          mitglied_aendern        MitgliedService.aendern
Löschen (Mitglied)          loescheMitglied       DELETE /api/mitglieder/{id}          mitglied_loeschen       MitgliedService.loeschen
Buchungen (Mitglied)        zeigeBuchungenVon     GET    /api/mitglieder/{id}/buchungen buchungen_eines_mitglieds BuchungService.fuer_mitglied
Tab «Kurse»                 ladeKurse             GET    /api/kurse                    kurse_auflisten         KursService.alle
Seite laden (Trainer-Liste) ladeTrainerAuswahl    GET    /api/trainer                  trainer_auflisten       KursService.trainer_liste
Speichern (Kurs, neu)       speichereKurs         POST   /api/kurse                    kurs_erfassen           KursService.erstellen
Speichern (Kurs, alt)       speichereKurs         PUT    /api/kurse/{id}               kurs_aendern            KursService.aendern
Löschen (Kurs)              loescheKurs           DELETE /api/kurse/{id}               kurs_loeschen           KursService.loeschen
Teilnehmende (Kurs)         zeigeBuchungenVon     GET    /api/kurse/{id}/buchungen     teilnehmende_eines_kurses BuchungService.fuer_kurs
Tab «Buchungen»             ladeBuchungsbereich   GET /api/mitglieder + GET /api/kurse kurse_auflisten usw.    (wie oben)
Buchen                      buche                 POST   /api/buchungen                kurs_buchen             BuchungService.buchen
Stornieren                  storniere             DELETE /api/buchungen/{id}           buchung_stornieren      BuchungService.stornieren

Ohne Server (nur JavaScript, keine Anfrage): «+ Neues Mitglied», «+ Neuer Kurs»,
«Bearbeiten» (füllt nur das Formular), «Abbrechen», × in der Meldung.
Vom Frontend nicht genutzt (nur über /docs aufrufbar): mitglied_abrufen, kurs_abrufen.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.business.dtos import KursDaten, MitgliedDaten
from app.business.exceptions import GeschaeftsregelVerletzt, NichtGefunden, UngueltigeEingabe
from app.business.services import (
    BuchungService,
    KursService,
    MitgliedService,
    get_buchung_service,
    get_kurs_service,
    get_mitglied_service,
)
from app.web.messages import (
    BuchungRequest,
    BuchungResponse,
    FehlerResponse,
    KursRequest,
    KursResponse,
    MitgliedRequest,
    MitgliedResponse,
)

# Sammelt alle Endpunkte dieser Datei. main.py hängt ihn mit dem Präfix /api
# an die App, darum wird z. B. "/kurse" von aussen zu "/api/kurse".
router = APIRouter()

# Kurzschreibweisen für die Dependency Injection: FastAPI erzeugt pro Request
# eine Session und damit den Business Service (siehe services.py, unten)
MitgliedSvc = Annotated[MitgliedService, Depends(get_mitglied_service)]
KursSvc = Annotated[KursService, Depends(get_kurs_service)]
BuchungSvc = Annotated[BuchungService, Depends(get_buchung_service)]

# Für die API-Doku unter /docs: welche Fehlerantworten es geben kann
FEHLER_404 = {404: {"model": FehlerResponse, "description": "Nicht gefunden"}}
FEHLER_400_409 = {
    400: {"model": FehlerResponse, "description": "Ungültige Eingabe"},
    409: {"model": FehlerResponse, "description": "Geschäftsregel verletzt"},
}


# ======================================================================
# Mitglieder
# ======================================================================
# So liest FastAPI die Parameter eines Endpunkts:
# - {mitglied_id} im Pfad          -> Pfadparameter, z. B. /mitglieder/3
# - einfacher Typ ohne Pfadangabe -> Query-Parameter, z. B. ?suche=anna
# - Pydantic-Modell (daten)        -> JSON aus dem Request-Body, wird geprüft (422)
# - Svc-Typ (service)              -> kommt per Dependency Injection
# Der Rückgabetyp (z. B. -> MitgliedResponse) legt fest, welche Felder als
# JSON zurückgehen: FastAPI baut die Response-Message aus dem DTO.

# KLICKPFAD: Tab «Mitglieder» und Suchfeld -> mitglieder.js ladeMitglieder()
#            -> weiter: MitgliedService.alle -> MitgliedRepository.find_all
@router.get("/mitglieder", tags=["Mitglieder"])
def mitglieder_auflisten(service: MitgliedSvc, suche: str | None = None) -> list[MitgliedResponse]:
    """Alle Mitglieder, optional gefiltert nach Name oder E-Mail (?suche=...)."""
    return service.alle(suche)


# Vom Frontend nicht genutzt (nur über /docs), gehört aber zur vollständigen REST-Ressource.
@router.get("/mitglieder/{mitglied_id}", tags=["Mitglieder"], responses=FEHLER_404)
def mitglied_abrufen(mitglied_id: int, service: MitgliedSvc) -> MitgliedResponse:
    return service.nach_id(mitglied_id)


# KLICKPFAD: «+ Neues Mitglied» -> Formular -> «Speichern» -> mitglieder.js speichereMitglied()
#            -> weiter: MitgliedService.erstellen -> MitgliedRepository.save (INSERT)
@router.post("/mitglieder", status_code=201, tags=["Mitglieder"], responses=FEHLER_400_409)
def mitglied_erfassen(daten: MitgliedRequest, service: MitgliedSvc) -> MitgliedResponse:
    # Message (Pydantic) -> DTO (Business Layer)
    return service.erstellen(MitgliedDaten(**daten.model_dump()))


# KLICKPFAD: «Bearbeiten» in der Zeile -> Formular -> «Speichern» -> mitglieder.js speichereMitglied()
#            -> weiter: MitgliedService.aendern -> MitgliedRepository.save (UPDATE)
@router.put("/mitglieder/{mitglied_id}", tags=["Mitglieder"], responses=FEHLER_404 | FEHLER_400_409)
def mitglied_aendern(mitglied_id: int, daten: MitgliedRequest, service: MitgliedSvc) -> MitgliedResponse:
    return service.aendern(mitglied_id, MitgliedDaten(**daten.model_dump()))


# KLICKPFAD: «Löschen» in der Mitgliederzeile -> mitglieder.js loescheMitglied()
#            -> weiter: MitgliedService.loeschen (GR-6) -> MitgliedRepository.delete
@router.delete("/mitglieder/{mitglied_id}", status_code=204, tags=["Mitglieder"],
               responses=FEHLER_404 | FEHLER_400_409)
def mitglied_loeschen(mitglied_id: int, service: MitgliedSvc) -> None:
    """Löscht ein Mitglied (nicht möglich, sobald es Buchungen hat, auch stornierte, GR-6).

    204 No Content: Erfolg ohne Inhalt in der Antwort.
    """
    service.loeschen(mitglied_id)


# KLICKPFAD: «Buchungen» in der Mitgliederzeile oder Übersicht im Tab «Buchungen»
#            -> buchungen.js ladeUebersicht() -> weiter: BuchungService.fuer_mitglied
@router.get("/mitglieder/{mitglied_id}/buchungen", tags=["Mitglieder"], responses=FEHLER_404)
def buchungen_eines_mitglieds(mitglied_id: int, service: BuchungSvc) -> list[BuchungResponse]:
    """Alle Buchungen eines Mitglieds (aktive und stornierte)."""
    return service.fuer_mitglied(mitglied_id)


# ======================================================================
# Kurse
# ======================================================================

# KLICKPFAD: kein Klick, beim Laden der Seite -> kurse.js ladeTrainerAuswahl()
#            -> weiter: KursService.trainer_liste (feste Liste TRAINER, keine Datenbank)
@router.get("/trainer", tags=["Kurse"])
def trainer_auflisten(service: KursSvc) -> list[str]:
    """Die fixen Trainer:innen des Studios (Auswahl im Kursformular)."""
    return service.trainer_liste()


# KLICKPFAD: Tab «Kurse» -> kurse.js ladeKurse(); auch Tab «Buchungen» (Kursauswahl)
#            -> weiter: KursService.alle -> KursRepository.find_all + BuchungRepository.count_aktive_pro_kurs
@router.get("/kurse", tags=["Kurse"])
def kurse_auflisten(service: KursSvc) -> list[KursResponse]:
    """Alle Kurse inkl. freier Plätze und Auslastung (GR-7)."""
    return service.alle()


# Vom Frontend nicht genutzt (nur über /docs), gehört aber zur vollständigen REST-Ressource.
@router.get("/kurse/{kurs_id}", tags=["Kurse"], responses=FEHLER_404)
def kurs_abrufen(kurs_id: int, service: KursSvc) -> KursResponse:
    return service.nach_id(kurs_id)


# KLICKPFAD: «+ Neuer Kurs» -> Formular -> «Speichern» -> kurse.js speichereKurs()
#            -> weiter: KursService.erstellen (GR-4, GR-8) -> KursRepository.save (INSERT)
@router.post("/kurse", status_code=201, tags=["Kurse"], responses=FEHLER_400_409)
def kurs_erfassen(daten: KursRequest, service: KursSvc) -> KursResponse:
    return service.erstellen(KursDaten(**daten.model_dump()))


# KLICKPFAD: «Bearbeiten» in der Kurszeile -> Formular -> «Speichern» -> kurse.js speichereKurs()
#            -> weiter: KursService.aendern (GR-3, GR-4, GR-6, GR-8) -> KursRepository.save (UPDATE)
@router.put("/kurse/{kurs_id}", tags=["Kurse"], responses=FEHLER_404 | FEHLER_400_409)
def kurs_aendern(kurs_id: int, daten: KursRequest, service: KursSvc) -> KursResponse:
    return service.aendern(kurs_id, KursDaten(**daten.model_dump()))


# KLICKPFAD: «Löschen» in der Kurszeile -> kurse.js loescheKurs()
#            -> weiter: KursService.loeschen (GR-6) -> KursRepository.delete
@router.delete("/kurse/{kurs_id}", status_code=204, tags=["Kurse"], responses=FEHLER_404 | FEHLER_400_409)
def kurs_loeschen(kurs_id: int, service: KursSvc) -> None:
    """Löscht einen Kurs (nicht möglich, sobald er Buchungen hat, auch stornierte, GR-6)."""
    service.loeschen(kurs_id)


# KLICKPFAD: «Teilnehmende» in der Kurszeile oder Übersicht im Tab «Buchungen» (Checkbox «nur aktive»)
#            -> buchungen.js ladeUebersicht() -> weiter: BuchungService.fuer_kurs
@router.get("/kurse/{kurs_id}/buchungen", tags=["Kurse"], responses=FEHLER_404)
def teilnehmende_eines_kurses(kurs_id: int, service: BuchungSvc, nur_aktive: bool = True) -> list[BuchungResponse]:
    """Teilnehmendenliste eines Kurses (mit ?nur_aktive=false auch stornierte)."""
    return service.fuer_kurs(kurs_id, nur_aktive)


# ======================================================================
# Buchungen
# ======================================================================

# KLICKPFAD: Tab «Buchungen» -> Mitglied und Kurs wählen -> «Buchen» -> buchungen.js buche()
#            -> weiter: BuchungService.buchen (GR-1 bis GR-4) -> BuchungRepository.save (INSERT)
@router.post("/buchungen", status_code=201, tags=["Buchungen"], responses=FEHLER_404 | FEHLER_400_409)
def kurs_buchen(daten: BuchungRequest, service: BuchungSvc) -> BuchungResponse:
    """Bucht einen Kurs für ein Mitglied (prüft GR-1 bis GR-4).

    POST, weil eine neue Ressource (Buchung) entsteht -> 201 Created.
    """
    # Hier steht bewusst keine Regel: Der Endpunkt reicht nur weiter.
    # Fehler (z. B. KursAusgebuchtError) fliegen aus dem Service heraus und
    # werden unten in fehlerbehandlung_einrichten zu 404/400/409.
    return service.buchen(daten.mitglied_id, daten.kurs_id)


# KLICKPFAD: «Stornieren» in der Buchungsliste -> buchungen.js storniere()
#            -> weiter: BuchungService.stornieren (GR-4) -> BuchungRepository.save (UPDATE status)
@router.delete("/buchungen/{buchung_id}", tags=["Buchungen"], responses=FEHLER_404 | FEHLER_400_409)
def buchung_stornieren(buchung_id: int, service: BuchungSvc) -> BuchungResponse:
    """Storniert eine Buchung (Status -> STORNIERT, bis 2 h vor Kursbeginn, GR-4).

    Die Buchung wird nicht gelöscht (Soft Delete), darum kommt sie mit dem
    neuen Status zurück. Ein wiederholter Aufruf hat keinen weiteren Effekt
    (idempotent).
    """
    return service.stornieren(buchung_id)


# ======================================================================
# Fehlerbehandlung: fachliche Exceptions -> HTTP-Statuscodes
# ======================================================================
# Statt in jedem Endpunkt try/except zu schreiben, wird die Übersetzung
# einmal zentral bei der FastAPI-App registriert (Aufruf in main.py).
# Jede Fehlerantwort hat die Form {"detail": "...", "code": "..."}.
#
# KLICKPFAD Fehlerfall (Beispiel «Buchen» bei vollem Kurs):
#   BuchungService.buchen wirft KursAusgebuchtError (services.py, GR-1)
#   -> der Endpunkt kurs_buchen fängt nichts ab, die Exception fliegt weiter
#   -> FastAPI findet hier den Handler für GeschaeftsregelVerletzt -> 409
#   -> im Browser läuft .fail(zeigeFehler) (static/js/allgemein.js)
#   -> die Meldung «Der Kurs ist ausgebucht.» erscheint unten rechts.

def _fehler(status: int, fehler: Exception) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": str(fehler), "code": fehler.code})


def fehlerbehandlung_einrichten(app: FastAPI) -> None:
    @app.exception_handler(NichtGefunden)
    def nicht_gefunden(request: Request, fehler: NichtGefunden) -> JSONResponse:
        return _fehler(404, fehler)  # 404 Not Found

    @app.exception_handler(UngueltigeEingabe)
    def ungueltige_eingabe(request: Request, fehler: UngueltigeEingabe) -> JSONResponse:
        return _fehler(400, fehler)  # 400 Bad Request

    @app.exception_handler(GeschaeftsregelVerletzt)
    def geschaeftsregel_verletzt(request: Request, fehler: GeschaeftsregelVerletzt) -> JSONResponse:
        # gilt auch für alle Unterklassen (KursAusgebuchtError, ZuJungError, ...)
        return _fehler(409, fehler)  # 409 Conflict
