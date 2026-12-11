"""Testdaten für die Entwicklung und die Vorführung.

Wird beim Start aufgerufen und füllt die Datenbank nur, wenn sie noch leer ist.
Die Kurszeiten werden relativ zu heute gesetzt, damit die Daten bei jedem
ersten Start aktuell sind (nur zukünftige Kurse sind buchbar, GR-4).

Die Daten sind so gewählt, dass man jede Regel und jede Anzeige im GUI
sofort ausprobieren kann:
    GR-1 Kapazität        «Spinning» ist voll (2 von 2)
    GR-2 Doppelbuchung    Anna hat «Yoga Flow» schon gebucht
    GR-3 Premium          Luca und Sara (Basic) können «HIIT Premium» nicht buchen
    GR-6 Löschschutz      Mitglieder/Kurse mit Buchungen lassen sich nicht löschen,
                          Jonas (ohne Buchungen) schon
    GR-7 Auslastung       grün (Yoga), orange ab 75 % (Pilates 3 von 4), rot (Spinning)
    vergangen             «Rückentraining» war gestern: Badge «Vorbei», Status
                          «Vergangen», wird beim Buchen nicht angeboten
    storniert             Saras Buchung für «Yoga Flow» (Checkbox «nur aktive»)
"""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.entities import AboTyp, Buchung, BuchungStatus, Kurs, Mitglied


def testdaten_einfuegen(db: Session) -> None:
    if db.scalars(select(Mitglied)).first() is not None:
        return  # schon Daten vorhanden, nichts tun

    heute = datetime.combine(date.today(), datetime.min.time())  # heute 00:00
    morgen = heute + timedelta(days=1)
    gestern = heute - timedelta(days=1)

    # ---- Mitglieder
    anna = Mitglied(vorname="Anna", nachname="Meier", email="anna.meier@example.ch",
                    geburtsdatum=date(1998, 4, 12), abo_typ=AboTyp.PREMIUM)
    luca = Mitglied(vorname="Luca", nachname="Rossi", email="luca.rossi@example.ch",
                    geburtsdatum=date(2001, 9, 3), abo_typ=AboTyp.BASIC)
    sara = Mitglied(vorname="Sara", nachname="Keller", email="sara.keller@example.ch",
                    geburtsdatum=date(1990, 1, 27), abo_typ=AboTyp.BASIC)
    # ohne Buchungen: zeigt, dass Löschen funktioniert (GR-6)
    jonas = Mitglied(vorname="Jonas", nachname="Weber", email="jonas.weber@example.ch",
                     geburtsdatum=date(2004, 6, 18), abo_typ=AboTyp.PREMIUM)

    # ---- Kurse
    # vergangen: gestern 18:00
    ruecken = Kurs(titel="Rückentraining", trainer="Jonas Brunner", startzeit=gestern + timedelta(hours=18),
                   dauer_min=60, max_teilnehmende=10, beschreibung="Kräftigung und Mobilisation")
    yoga = Kurs(titel="Yoga Flow", trainer="Nina Frei", startzeit=morgen + timedelta(hours=18),
                dauer_min=60, max_teilnehmende=12, beschreibung="Ruhiges Vinyasa für alle Levels")
    spinning = Kurs(titel="Spinning", trainer="Marco Huber", startzeit=morgen + timedelta(days=1, hours=7),
                    dauer_min=60, max_teilnehmende=2)
    hiit = Kurs(titel="HIIT Premium", trainer="Lea Baumann", startzeit=morgen + timedelta(days=2, hours=19),
                dauer_min=30, max_teilnehmende=8, nur_premium=True)
    pilates = Kurs(titel="Pilates", trainer="Selin Aydin", startzeit=morgen + timedelta(days=3, hours=9),
                   dauer_min=90, max_teilnehmende=4)

    db.add_all([anna, luca, sara, jonas, ruecken, yoga, spinning, hiit, pilates])
    db.add_all([
        # Buchungen für den vergangenen Kurs, gebucht vor zwei bzw. drei Tagen
        Buchung(mitglied=anna, kurs=ruecken, buchungszeit=heute - timedelta(days=3) + timedelta(hours=10)),
        Buchung(mitglied=luca, kurs=ruecken, buchungszeit=heute - timedelta(days=2) + timedelta(hours=14)),
        Buchung(mitglied=anna, kurs=yoga),
        Buchung(mitglied=luca, kurs=yoga),
        Buchung(mitglied=sara, kurs=yoga, status=BuchungStatus.STORNIERT),
        Buchung(mitglied=anna, kurs=spinning),
        Buchung(mitglied=sara, kurs=spinning),  # Spinning ist damit voll (2 von 2)
        Buchung(mitglied=anna, kurs=hiit),
        Buchung(mitglied=anna, kurs=pilates),
        Buchung(mitglied=luca, kurs=pilates),
        Buchung(mitglied=sara, kurs=pilates),  # Pilates: 3 von 4 = 75 %, Balken orange
    ])
    db.commit()
