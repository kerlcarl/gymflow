"""Tests für die Prüfung der Eingaben (Messages im Service Layer, Plausibilität).

Die Messages (Pydantic) werden hier direkt erzeugt, so wie FastAPI es mit dem
JSON eines Requests tut.

Ausführen im Projektordner mit:  pytest
"""
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.business.exceptions import UngueltigeEingabe
from app.business.services import MitgliedService
from app.web.messages import KursRequest, MitgliedRequest
from tests.conftest import mitglied_daten


def kurs_json(**aenderungen) -> dict:
    """Gültiges JSON für einen Kurs, wie es das GUI schickt."""
    werte = dict(titel="Yoga", trainer="Nina", startzeit="2027-01-01T10:00:00",
                 dauer_min=60, max_teilnehmende=10)
    werte.update(aenderungen)
    return werte


def mitglied_json(**aenderungen) -> dict:
    """Gültiges JSON für ein Mitglied, wie es das GUI schickt."""
    werte = dict(vorname="Anna", nachname="Meier", email="anna@example.ch",
                 geburtsdatum="1998-04-12", abo_typ="BASIC")
    werte.update(aenderungen)
    return werte


# ---------------------------------------------------------------- Nur Leerzeichen
# FastAPI antwortet auf einen ValidationError mit 422.

@pytest.mark.parametrize("feld", ["vorname", "nachname"])
def test_mitglied_name_nur_aus_leerzeichen_wird_abgelehnt(feld):
    with pytest.raises(ValidationError):
        MitgliedRequest(**mitglied_json(**{feld: "   "}))


def test_kurstitel_nur_aus_leerzeichen_wird_abgelehnt():
    with pytest.raises(ValidationError):
        KursRequest(**kurs_json(titel="   "))


def test_leerzeichen_am_rand_werden_entfernt():
    mitglied = MitgliedRequest(**mitglied_json(vorname="  Anna ", email=" anna@example.ch "))
    assert mitglied.vorname == "Anna"
    assert mitglied.email == "anna@example.ch"


# ---------------------------------------------------------------- Startzeit mit Zeitzone

def test_startzeit_ohne_zeitzone_bleibt_unveraendert():
    kurs = KursRequest(**kurs_json(startzeit="2027-01-01T10:00:00"))
    assert kurs.startzeit == datetime(2027, 1, 1, 10, 0)
    assert kurs.startzeit.tzinfo is None


def test_startzeit_mit_zeitzone_wird_in_lokalzeit_umgerechnet():
    kurs = KursRequest(**kurs_json(startzeit="2027-01-01T10:00:00Z"))
    erwartet = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    assert kurs.startzeit == erwartet
    # ohne Zeitzone, damit der Vergleich mit datetime.now() funktioniert
    assert kurs.startzeit.tzinfo is None


# ---------------------------------------------------------------- Höchstalter Mitglied

def test_mitglied_aelter_als_120_wird_abgelehnt(db):
    with pytest.raises(UngueltigeEingabe):
        MitgliedService(db).erstellen(mitglied_daten(geburtsdatum=date(1800, 1, 1)))


def test_mitglied_mit_120_jahren_ist_gueltig(db):
    geburtsdatum = date(date.today().year - 120, 1, 1)  # hatte dieses Jahr schon Geburtstag
    mitglied = MitgliedService(db).erstellen(mitglied_daten(geburtsdatum=geburtsdatum))
    assert mitglied.alter == 120
