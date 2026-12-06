"""Tests für die Prüfung der Eingaben (Messages im Service Layer, Plausibilität).

Die Messages (Pydantic) werden hier direkt erzeugt, so wie FastAPI es mit dem
JSON eines Requests tut. Ungültige Werte führen zu einem ValidationError,
den FastAPI als Antwort 422 an den Client schickt.

Ausführen im Projektordner mit:  pytest
"""
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.business.exceptions import UngueltigeEingabe
from app.business.services import MitgliedService
from app.web.messages import KursRequest
from tests.conftest import mitglied_daten


def kurs_json(**aenderungen) -> dict:
    """Gültiges JSON für einen Kurs, wie es das GUI schickt."""
    werte = dict(titel="Yoga", trainer="Nina", startzeit="2027-01-01T10:00:00",
                 dauer_min=60, max_teilnehmende=10)
    werte.update(aenderungen)
    return werte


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


# ---------------------------------------------------------------- Obergrenzen Kurs

def test_kurs_mit_zu_langer_dauer_wird_abgelehnt():
    with pytest.raises(ValidationError):
        KursRequest(**kurs_json(dauer_min=301))


def test_kurs_mit_zu_vielen_plaetzen_wird_abgelehnt():
    with pytest.raises(ValidationError):
        KursRequest(**kurs_json(max_teilnehmende=101))


def test_kurs_an_den_obergrenzen_ist_gueltig():
    kurs = KursRequest(**kurs_json(dauer_min=300, max_teilnehmende=100))
    assert kurs.dauer_min == 300
    assert kurs.max_teilnehmende == 100


# ---------------------------------------------------------------- Höchstalter Mitglied

def test_mitglied_aelter_als_120_wird_abgelehnt(db):
    with pytest.raises(UngueltigeEingabe):
        MitgliedService(db).erstellen(mitglied_daten(geburtsdatum=date(1800, 1, 1)))


def test_mitglied_mit_120_jahren_ist_gueltig(db):
    geburtsdatum = date(date.today().year - 120, 1, 1)  # hatte dieses Jahr schon Geburtstag
    mitglied = MitgliedService(db).erstellen(mitglied_daten(geburtsdatum=geburtsdatum))
    assert mitglied.alter == 120
