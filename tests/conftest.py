"""Gemeinsame Vorbereitung für alle Tests.

Jeder Test bekommt eine eigene, leere Datenbank im Arbeitsspeicher
(SQLite in-memory). So braucht es für die Tests kein MySQL, und die Tests
beeinflussen sich nicht gegenseitig.
"""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.business.dtos import KursDaten, MitgliedDaten
from app.business.services import KursService, MitgliedService
from app.persistence import entities  # noqa: F401  (registriert die Tabellen bei Base)
from app.persistence.database import Base
from app.persistence.entities import Buchung, Kurs


@pytest.fixture
def db():
    """Eine leere Datenbank-Session pro Test."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as session:
        yield session


def mitglied_daten(**aenderungen) -> MitgliedDaten:
    """Gültige Eingabedaten für ein Mitglied; einzelne Werte lassen sich überschreiben."""
    werte = dict(vorname="Anna", nachname="Meier", email="anna@example.ch",
                 geburtsdatum=date(1998, 4, 12), abo_typ="BASIC")
    werte.update(aenderungen)
    return MitgliedDaten(**werte)


def kurs_daten(**aenderungen) -> KursDaten:
    """Gültige Eingabedaten für einen Kurs in drei Tagen."""
    werte = dict(titel="Yoga", trainer="Nina Frei", startzeit=datetime.now() + timedelta(days=3),
                 dauer_min=60, max_teilnehmende=10, nur_premium=False)
    werte.update(aenderungen)
    return KursDaten(**werte)


def neues_mitglied(db, **aenderungen):
    return MitgliedService(db).erstellen(mitglied_daten(**aenderungen))


def neuer_kurs(db, **aenderungen):
    return KursService(db).erstellen(kurs_daten(**aenderungen))


def vergangener_kurs_mit_buchung(db, mitglied_id: int, **aenderungen) -> Kurs:
    """Kurs von gestern mit einer aktiven Buchung.

    Über die Services ginge das nicht mehr (GR-4), darum direkt über die
    Session, so wie ein Kurs, der inzwischen stattgefunden hat.
    """
    werte = dict(titel="Gestern", trainer="Nina", startzeit=datetime.now() - timedelta(days=1),
                 dauer_min=60, max_teilnehmende=10, nur_premium=False)
    werte.update(aenderungen)
    kurs = Kurs(**werte)
    db.add(kurs)
    db.flush()
    db.add(Buchung(mitglied_id=mitglied_id, kurs_id=kurs.kurs_id))
    db.commit()
    return kurs
