"""Tests für die Geschäftsregeln GR-1 bis GR-7 im Business Layer.

Jeder Test prüft genau eine Regel. Aufbau immer gleich:
1. Ausgangslage herstellen (Mitglieder, Kurse, Buchungen)
2. Aktion ausführen
3. Prüfen, ob das Ergebnis stimmt bzw. der erwartete Fehler kommt

Ausführen im Projektordner mit:  pytest
"""
from datetime import datetime, timedelta

import pytest

from app.business.exceptions import (
    BasicBuchungenVorhandenError,
    DoppelbuchungError,
    EmailVergebenError,
    HatBuchungenError,
    KapazitaetZuKleinError,
    KursAusgebuchtError,
    KursVorbeiError,
    NurPremiumError,
    PremiumBuchungenVorhandenError,
    StartzeitVergangenError,
    StornofristAbgelaufenError,
    TrainerBelegtError,
    UngueltigeEingabe,
    ZuJungError,
)
from app.business.services import BuchungService, KursService, MitgliedService
from tests.conftest import (
    kurs_daten,
    mitglied_daten,
    neuer_kurs,
    neues_mitglied,
    vergangener_kurs_mit_buchung,
)


# ---------------------------------------------------------------- GR-1 Kapazität

def test_gr1_voller_kurs_kann_nicht_gebucht_werden(db):
    kurs = neuer_kurs(db, max_teilnehmende=1)
    anna = neues_mitglied(db, email="anna@example.ch")
    luca = neues_mitglied(db, vorname="Luca", email="luca@example.ch")
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    with pytest.raises(KursAusgebuchtError):
        BuchungService(db).buchen(luca.mitglied_id, kurs.kurs_id)


# ---------------------------------------------------------------- GR-2 Doppelbuchung

def test_gr2_doppelbuchung_wird_abgelehnt(db):
    kurs = neuer_kurs(db)
    anna = neues_mitglied(db)
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    with pytest.raises(DoppelbuchungError):
        BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)


def test_gr2_nach_stornierung_erneut_buchbar(db):
    kurs = neuer_kurs(db)
    anna = neues_mitglied(db)
    buchung = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)
    BuchungService(db).stornieren(buchung.buchung_id)

    neu = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)
    assert neu.status == "AKTIV"


# ---------------------------------------------------------------- GR-3 Premium

def test_gr3_basic_mitglied_kann_premium_kurs_nicht_buchen(db):
    kurs = neuer_kurs(db, nur_premium=True)
    luca = neues_mitglied(db, abo_typ="BASIC")

    with pytest.raises(NurPremiumError):
        BuchungService(db).buchen(luca.mitglied_id, kurs.kurs_id)


def test_gr3_herabstufen_mit_premium_buchung_wird_abgelehnt(db):
    """Lücke 1: Premium-Buchung darf nicht durch Herabstufen ungültig werden."""
    kurs = neuer_kurs(db, nur_premium=True)
    anna = neues_mitglied(db, abo_typ="PREMIUM")
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    with pytest.raises(PremiumBuchungenVorhandenError):
        MitgliedService(db).aendern(anna.mitglied_id, mitglied_daten(abo_typ="BASIC"))
    db.rollback()
    assert MitgliedService(db).nach_id(anna.mitglied_id).abo_typ == "PREMIUM"


def test_gr3_herabstufen_nach_stornierung_erlaubt(db):
    kurs = neuer_kurs(db, nur_premium=True)
    anna = neues_mitglied(db, abo_typ="PREMIUM")
    buchung = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)
    BuchungService(db).stornieren(buchung.buchung_id)

    geaendert = MitgliedService(db).aendern(anna.mitglied_id, mitglied_daten(abo_typ="BASIC"))
    assert geaendert.abo_typ == "BASIC"


def test_gr3_herabstufen_mit_vergangener_premium_buchung_erlaubt(db):
    anna = neues_mitglied(db, abo_typ="PREMIUM")
    vergangener_kurs_mit_buchung(db, anna.mitglied_id, nur_premium=True)

    geaendert = MitgliedService(db).aendern(anna.mitglied_id, mitglied_daten(abo_typ="BASIC"))
    assert geaendert.abo_typ == "BASIC"


def test_gr3_kurs_auf_premium_mit_basic_buchung_wird_abgelehnt(db):
    """Lücke 2: Kurs darf nicht nachträglich «nur Premium» werden."""
    kurs = neuer_kurs(db, nur_premium=False)
    luca = neues_mitglied(db, abo_typ="BASIC")
    BuchungService(db).buchen(luca.mitglied_id, kurs.kurs_id)

    neue_daten = kurs_daten(startzeit=kurs.startzeit, nur_premium=True)
    with pytest.raises(BasicBuchungenVorhandenError):
        KursService(db).aendern(kurs.kurs_id, neue_daten)


def test_gr3_kurs_auf_premium_nur_mit_premium_buchungen_erlaubt(db):
    kurs = neuer_kurs(db, nur_premium=False)
    anna = neues_mitglied(db, abo_typ="PREMIUM")
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    neue_daten = kurs_daten(startzeit=kurs.startzeit, nur_premium=True)
    assert KursService(db).aendern(kurs.kurs_id, neue_daten).nur_premium is True


# ---------------------------------------------------------------- GR-4 Zeitregeln

def test_gr4_vergangener_kurs_kann_nicht_gebucht_werden(db):
    anna = neues_mitglied(db)
    luca = neues_mitglied(db, vorname="Luca", email="luca@example.ch")
    kurs = vergangener_kurs_mit_buchung(db, anna.mitglied_id)

    with pytest.raises(KursVorbeiError):
        BuchungService(db).buchen(luca.mitglied_id, kurs.kurs_id)


def test_gr4_stornierung_weniger_als_2h_vor_beginn_wird_abgelehnt(db):
    kurs = neuer_kurs(db, startzeit=datetime.now() + timedelta(hours=1))
    anna = neues_mitglied(db)
    buchung = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    assert buchung.stornierbar is False
    with pytest.raises(StornofristAbgelaufenError):
        BuchungService(db).stornieren(buchung.buchung_id)


def test_gr4_stornieren_ist_idempotent(db):
    kurs = neuer_kurs(db)
    anna = neues_mitglied(db)
    buchung = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    erstes = BuchungService(db).stornieren(buchung.buchung_id)
    zweites = BuchungService(db).stornieren(buchung.buchung_id)
    assert erstes.status == zweites.status == "STORNIERT"


def test_gr4_kurs_in_vergangenheit_kann_nicht_erfasst_werden(db):
    """Lücke 3: Kurs mit Startzeit in der Vergangenheit wäre nie buchbar."""
    with pytest.raises(StartzeitVergangenError):
        neuer_kurs(db, startzeit=datetime(2020, 1, 1, 10, 0))


def test_gr4_kurs_kann_nicht_in_vergangenheit_verschoben_werden(db):
    """Lücke 4 (Teil 1): Verschieben in die Vergangenheit ist nicht möglich."""
    kurs = neuer_kurs(db)

    with pytest.raises(StartzeitVergangenError):
        KursService(db).aendern(kurs.kurs_id, kurs_daten(startzeit=datetime.now() - timedelta(days=1)))


def test_gr4_titel_eines_vergangenen_kurses_aenderbar(db):
    anna = neues_mitglied(db)
    kurs = vergangener_kurs_mit_buchung(db, anna.mitglied_id)

    neue_daten = kurs_daten(titel="Yoga (Korrektur)", startzeit=kurs.startzeit)
    assert KursService(db).aendern(kurs.kurs_id, neue_daten).titel == "Yoga (Korrektur)"


# ---------------------------------------------------------------- Kursangebot

def test_kurs_nur_mit_dauer_30_60_oder_90(db):
    with pytest.raises(UngueltigeEingabe):
        neuer_kurs(db, dauer_min=45)
    assert neuer_kurs(db, dauer_min=90).dauer_min == 90


def test_kurs_hoechstens_30_teilnehmende(db):
    with pytest.raises(UngueltigeEingabe):
        neuer_kurs(db, max_teilnehmende=31)
    assert neuer_kurs(db, max_teilnehmende=30).max_teilnehmende == 30


def test_trainer_muss_aus_der_liste_sein(db):
    with pytest.raises(UngueltigeEingabe):
        neuer_kurs(db, trainer="Carl Klein")
    assert "Nina Frei" in KursService(db).trainer_liste()


# ---------------------------------------------------------------- GR-8 Trainer-Verfügbarkeit

BEGINN = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=5)


def test_gr8_trainer_kann_nicht_zwei_kurse_gleichzeitig_leiten(db):
    neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN, dauer_min=60)

    with pytest.raises(TrainerBelegtError):
        neuer_kurs(db, titel="Yoga Basic", trainer="Nina Frei", startzeit=BEGINN, dauer_min=90)


def test_gr8_teilweise_ueberschneidung_wird_erkannt(db):
    neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN, dauer_min=60)

    with pytest.raises(TrainerBelegtError):  # 10:30 liegt mitten im Kurs 10:00–11:00
        neuer_kurs(db, titel="Pilates", trainer="Nina Frei", startzeit=BEGINN + timedelta(minutes=30))


def test_gr8_kurse_direkt_nacheinander_erlaubt(db):
    neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN, dauer_min=60)

    danach = neuer_kurs(db, titel="Pilates", trainer="Nina Frei", startzeit=BEGINN + timedelta(minutes=60))
    assert danach.trainer == "Nina Frei"


def test_gr8_anderer_trainer_zur_selben_zeit_erlaubt(db):
    neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN)

    assert neuer_kurs(db, titel="Spinning", trainer="Marco Huber", startzeit=BEGINN).trainer == "Marco Huber"


def test_gr8_verschieben_in_belegte_zeit_wird_abgelehnt(db):
    neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN)
    pilates = neuer_kurs(db, titel="Pilates", trainer="Nina Frei", startzeit=BEGINN + timedelta(hours=3))

    with pytest.raises(TrainerBelegtError):
        KursService(db).aendern(pilates.kurs_id, kurs_daten(titel="Pilates", startzeit=BEGINN))


def test_gr8_kurs_kollidiert_nicht_mit_sich_selbst(db):
    yoga = neuer_kurs(db, titel="Yoga", trainer="Nina Frei", startzeit=BEGINN, dauer_min=60)

    geaendert = KursService(db).aendern(yoga.kurs_id, kurs_daten(titel="Yoga", startzeit=BEGINN, dauer_min=90))
    assert geaendert.dauer_min == 90


# ---------------------------------------------------------------- GR-5 Mitgliedsdaten

def test_gr5_mindestalter_16(db):
    zu_jung = datetime.now().date().replace(year=datetime.now().year - 15)
    with pytest.raises(ZuJungError):
        neues_mitglied(db, geburtsdatum=zu_jung)


def test_gr5_email_eindeutig_unabhaengig_von_gross_klein(db):
    neues_mitglied(db, email="anna@example.ch")
    with pytest.raises(EmailVergebenError):
        neues_mitglied(db, vorname="Andere", email="Anna@Example.ch")


# ---------------------------------------------------------------- GR-6 Löschschutz

def test_gr6_mitglied_ohne_buchungen_kann_geloescht_werden(db):
    anna = neues_mitglied(db)
    MitgliedService(db).loeschen(anna.mitglied_id)
    assert MitgliedService(db).alle() == []


def test_gr6_mitglied_mit_stornierter_buchung_kann_nicht_geloescht_werden(db):
    """Lücke 4 (Teil 2): Auch stornierte Buchungen gehören zur Historie."""
    kurs = neuer_kurs(db)
    anna = neues_mitglied(db)
    buchung = BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)
    BuchungService(db).stornieren(buchung.buchung_id)

    with pytest.raises(HatBuchungenError):
        MitgliedService(db).loeschen(anna.mitglied_id)


def test_gr6_vergangener_kurs_mit_buchung_kann_nicht_geloescht_werden(db):
    """Lücke 4 (Teil 2): Die Buchungshistorie eines Kurses bleibt erhalten."""
    anna = neues_mitglied(db)
    kurs = vergangener_kurs_mit_buchung(db, anna.mitglied_id)

    with pytest.raises(HatBuchungenError):
        KursService(db).loeschen(kurs.kurs_id)
    db.rollback()
    assert len(BuchungService(db).fuer_kurs(kurs.kurs_id)) == 1


def test_gr6_kapazitaet_nicht_unter_aktive_buchungen(db):
    kurs = neuer_kurs(db, max_teilnehmende=5)
    anna = neues_mitglied(db, email="anna@example.ch")
    luca = neues_mitglied(db, vorname="Luca", email="luca@example.ch")
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)
    BuchungService(db).buchen(luca.mitglied_id, kurs.kurs_id)

    with pytest.raises(KapazitaetZuKleinError):
        KursService(db).aendern(kurs.kurs_id, kurs_daten(startzeit=kurs.startzeit, max_teilnehmende=1))


# ---------------------------------------------------------------- GR-7 Kennzahlen

def test_gr7_freie_plaetze_und_auslastung(db):
    kurs = neuer_kurs(db, max_teilnehmende=4)
    anna = neues_mitglied(db)
    BuchungService(db).buchen(anna.mitglied_id, kurs.kurs_id)

    ergebnis = KursService(db).nach_id(kurs.kurs_id)
    assert ergebnis.aktive_buchungen == 1
    assert ergebnis.freie_plaetze == 3
    assert ergebnis.auslastung_prozent == 25


def test_kurs_vergangen_wird_berechnet(db):
    anna = neues_mitglied(db)
    gestern = vergangener_kurs_mit_buchung(db, anna.mitglied_id)
    kommend = neuer_kurs(db)

    assert KursService(db).nach_id(gestern.kurs_id).vergangen is True
    assert KursService(db).nach_id(kommend.kurs_id).vergangen is False
    # auch in der Kursliste (eigener Weg über count_aktive_pro_kurs)
    assert {k.titel: k.vergangen for k in KursService(db).alle()} == {"Gestern": True, "Yoga": False}


def test_vergangene_buchung_wird_als_vergangen_markiert(db):
    anna = neues_mitglied(db)
    vergangener_kurs_mit_buchung(db, anna.mitglied_id)

    buchung = BuchungService(db).fuer_mitglied(anna.mitglied_id)[0]
    assert buchung.vergangen is True
    assert buchung.stornierbar is False
