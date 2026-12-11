"""Business Services: MitgliedService, KursService, BuchungService.

Hier werden die Geschäftsregeln umgesetzt:
    GR-1 Kapazität            GR-5 Mindestalter 16 / E-Mail eindeutig
    GR-2 Keine Doppelbuchung  GR-6 Löschschutz (nur ohne Buchungen), Kapazität
    GR-3 Premium-Kurse        GR-7 Freie Plätze / Auslastung berechnen
    GR-4 Zeitregeln (Kurse starten in der Zukunft, Stornierung bis 2 h vorher)
    GR-8 Trainer-Verfügbarkeit (keine zwei Kurse gleichzeitig)

GR-3, GR-4 und GR-6 gelten nicht nur beim Buchen, sondern auch beim Ändern
und Löschen von Mitgliedern und Kursen, damit sie nicht umgangen werden können.

Aufbau jedes Service (Schaaf, 2026, Einheit 3):
- bekommt die Session im Konstruktor (Constructor Injection)
- greift nur über die Repositories auf die DB zu, schreibt kein SQL
- prüft die Geschäftsregeln und wirft bei einem Verstoss eine Exception
- schliesst Änderungen mit commit() ab (Transaktionsgrenze); passiert vorher
  ein Fehler, wird nichts gespeichert
- gibt nur DTOs zurück, nie Entitäten
"""
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.business.dtos import BuchungDTO, KursDaten, KursDTO, MitgliedDaten, MitgliedDTO
from app.business.exceptions import (
    DoppelbuchungError,
    EmailVergebenError,
    BasicBuchungenVorhandenError,
    HatBuchungenError,
    KapazitaetZuKleinError,
    KursAusgebuchtError,
    KursVorbeiError,
    NichtGefunden,
    NurPremiumError,
    PremiumBuchungenVorhandenError,
    StartzeitVergangenError,
    StornofristAbgelaufenError,
    TrainerBelegtError,
    UngueltigeEingabe,
    ZuJungError,
)
from app.persistence.repositories import BuchungRepository, KursRepository, MitgliedRepository
from app.persistence.database import get_db
from app.persistence.entities import AboTyp, Buchung, BuchungStatus, Kurs, Mitglied

MINDESTALTER = 16  # GR-5
HOECHSTALTER = 120  # Plausibilität: älter ist ein Tippfehler beim Geburtsdatum
STORNOFRIST = timedelta(hours=2)  # GR-4
ERLAUBTE_DAUERN_MIN = (30, 60, 90)  # Kursangebot: nur diese Kurslängen
MAX_TEILNEHMENDE = 30  # grösste Kursgrösse, die das Studio anbietet
# Fixe Trainer:innen des Studios. Einzige Stelle mit den Namen: das Formular
# holt die Liste über GET /api/trainer.
TRAINER = (
    "Nina Frei",
    "Marco Huber",
    "Lea Baumann",
    "Jonas Brunner",
    "Selin Aydin",
    "David Steiner",
)


# ======================================================================
# Hilfsfunktionen
# ======================================================================

def berechne_alter(geburtsdatum: date, heute: date) -> int:
    """Alter in ganzen Jahren."""
    alter = heute.year - geburtsdatum.year
    # Hatte die Person dieses Jahr noch nicht Geburtstag, ist sie ein Jahr jünger
    if (heute.month, heute.day) < (geburtsdatum.month, geburtsdatum.day):
        alter -= 1
    return alter


def ist_vergangen(kurs_startzeit: datetime, jetzt: datetime) -> bool:
    """Hat der Kurs schon begonnen? Wird berechnet, nicht gespeichert."""
    return kurs_startzeit <= jetzt


def stornofrist_abgelaufen(kurs_startzeit: datetime, jetzt: datetime) -> bool:
    """GR-4: Weniger als 2 Stunden bis Kursbeginn (oder schon vorbei)?"""
    return kurs_startzeit - jetzt < STORNOFRIST


def zu_mitglied_dto(mitglied: Mitglied) -> MitgliedDTO:
    """Entität -> DTO."""
    return MitgliedDTO(
        mitglied_id=mitglied.mitglied_id,
        vorname=mitglied.vorname,
        nachname=mitglied.nachname,
        email=mitglied.email,
        geburtsdatum=mitglied.geburtsdatum,
        alter=berechne_alter(mitglied.geburtsdatum, date.today()),
        abo_typ=mitglied.abo_typ.value,
        eintrittsdatum=mitglied.eintrittsdatum,
    )


def zu_buchung_dto(buchung: Buchung) -> BuchungDTO:
    """Entität -> DTO.

    vergangen und stornierbar werden bei jeder Abfrage berechnet und nicht
    gespeichert (wie freie Plätze und Alter). So können sie nie veralten,
    und das Frontend muss die Stornofrist (GR-4) nicht selbst kennen.
    """
    jetzt = datetime.now()
    return BuchungDTO(
        buchung_id=buchung.buchung_id,
        mitglied_id=buchung.mitglied_id,
        mitglied_name=f"{buchung.mitglied.vorname} {buchung.mitglied.nachname}",
        kurs_id=buchung.kurs_id,
        kurs_titel=buchung.kurs.titel,
        kurs_startzeit=buchung.kurs.startzeit,
        buchungszeit=buchung.buchungszeit,
        status=buchung.status.value,
        vergangen=ist_vergangen(buchung.kurs.startzeit, jetzt),
        stornierbar=(
            buchung.status == BuchungStatus.AKTIV
            and not stornofrist_abgelaufen(buchung.kurs.startzeit, jetzt)
        ),
    )


# ======================================================================
# MitgliedService
# ======================================================================

class MitgliedService:
    def __init__(self, db: Session):
        self.db = db
        self.mitglieder = MitgliedRepository(db)

    # KLICKPFAD: von api.py mitglieder_auflisten (GET /api/mitglieder) <- Tab «Mitglieder», Suche
    def alle(self, suche: str | None = None) -> list[MitgliedDTO]:
        return [zu_mitglied_dto(m) for m in self.mitglieder.find_all(suche)]

    # von api.py mitglied_abrufen (GET /api/mitglieder/{id}), vom Frontend nicht genutzt
    def nach_id(self, mitglied_id: int) -> MitgliedDTO:
        return zu_mitglied_dto(self._laden(mitglied_id))

    # KLICKPFAD: von api.py mitglied_erfassen (POST /api/mitglieder) <- «Speichern» (neues Mitglied)
    def erstellen(self, daten: MitgliedDaten) -> MitgliedDTO:
        # Typischer Ablauf jeder Schreib-Methode:
        # 1. prüfen (wirft bei Verstoss eine Exception, dann wird nichts gespeichert)
        # 2. Entität erzeugen bzw. ändern
        # 3. über das Repository speichern (flush)
        # 4. commit() schliesst die Transaktion ab
        # 5. DTO zurückgeben
        abo_typ = self._pruefen(daten)
        mitglied = Mitglied(
            vorname=daten.vorname.strip(),
            nachname=daten.nachname.strip(),
            # klein schreiben, damit Anna@x.ch und anna@x.ch als gleich gelten (GR-5)
            email=daten.email.strip().lower(),
            geburtsdatum=daten.geburtsdatum,
            abo_typ=abo_typ,
        )
        self.mitglieder.save(mitglied)
        self.db.commit()
        return zu_mitglied_dto(mitglied)

    # KLICKPFAD: von api.py mitglied_aendern (PUT /api/mitglieder/{id}) <- «Bearbeiten» + «Speichern»
    def aendern(self, mitglied_id: int, daten: MitgliedDaten) -> MitgliedDTO:
        mitglied = self._laden(mitglied_id)
        abo_typ = self._pruefen(daten, mitglied_id=mitglied_id)

        # GR-3 auch beim Ändern: Wer noch kommende Premium-Kurse gebucht hat,
        # darf nicht auf Basic herabgestuft werden
        if abo_typ == AboTyp.BASIC and mitglied.abo_typ == AboTyp.PREMIUM:
            jetzt = datetime.now()
            # mitglied.buchungen: SQLAlchemy lädt die Buchungen über die
            # relationship erst beim ersten Zugriff nach (Lazy Loading)
            for buchung in mitglied.buchungen:
                if (buchung.status == BuchungStatus.AKTIV
                        and buchung.kurs.nur_premium
                        and buchung.kurs.startzeit > jetzt):
                    raise PremiumBuchungenVorhandenError(
                        "Das Mitglied hat noch Buchungen für Premium-Kurse. "
                        "Bitte diese zuerst stornieren."
                    )

        mitglied.vorname = daten.vorname.strip()
        mitglied.nachname = daten.nachname.strip()
        mitglied.email = daten.email.strip().lower()
        mitglied.geburtsdatum = daten.geburtsdatum
        mitglied.abo_typ = abo_typ
        self.mitglieder.save(mitglied)
        self.db.commit()
        return zu_mitglied_dto(mitglied)

    # KLICKPFAD: von api.py mitglied_loeschen (DELETE /api/mitglieder/{id}) <- «Löschen» (Mitglied)
    def loeschen(self, mitglied_id: int) -> None:
        mitglied = self._laden(mitglied_id)
        # GR-6: Löschen nur, wenn es nie eine Buchung gab (egal ob aktiv,
        # storniert oder vergangen). So bleibt die Buchungshistorie erhalten.
        if mitglied.buchungen:
            raise HatBuchungenError(
                "Das Mitglied hat Buchungen und kann deshalb nicht gelöscht werden. "
                "Die Buchungshistorie bleibt erhalten."
            )
        self.mitglieder.delete(mitglied)
        self.db.commit()

    # ---- intern ----

    def _laden(self, mitglied_id: int) -> Mitglied:
        mitglied = self.mitglieder.find_by_id(mitglied_id)
        if mitglied is None:
            raise NichtGefunden(f"Mitglied {mitglied_id} nicht gefunden.")
        return mitglied

    def _pruefen(self, daten: MitgliedDaten, mitglied_id: int | None = None) -> AboTyp:
        """Prüft GR-5 und den Abo-Typ. Gibt den Abo-Typ als Enum zurück.

        mitglied_id ist beim Ändern gesetzt, damit das Mitglied seine eigene
        E-Mail-Adresse behalten darf.
        """
        alter = berechne_alter(daten.geburtsdatum, date.today())

        # Plausibilität: ein Alter über 120 Jahre ist ein Eingabefehler
        if alter > HOECHSTALTER:
            raise UngueltigeEingabe("Das Geburtsdatum ist nicht plausibel (Alter über 120 Jahre).")

        # GR-5: Mindestalter
        if alter < MINDESTALTER:
            raise ZuJungError(f"Mitglieder müssen mindestens {MINDESTALTER} Jahre alt sein.")

        # GR-5: E-Mail eindeutig
        vorhanden = self.mitglieder.find_by_email(daten.email.strip().lower())
        if vorhanden is not None and vorhanden.mitglied_id != mitglied_id:
            raise EmailVergebenError(f"Die E-Mail-Adresse {daten.email} ist bereits vergeben.")

        # Abo-Typ muss BASIC oder PREMIUM sein
        try:
            return AboTyp(daten.abo_typ)
        except ValueError:
            raise UngueltigeEingabe(f"Unbekannter Abo-Typ: {daten.abo_typ}")


# ======================================================================
# KursService
# ======================================================================

class KursService:
    def __init__(self, db: Session):
        self.db = db
        self.kurse = KursRepository(db)
        self.buchungen = BuchungRepository(db)

    # KLICKPFAD: von api.py kurse_auflisten (GET /api/kurse) <- Tab «Kurse» und Tab «Buchungen»
    def alle(self) -> list[KursDTO]:
        # Aktive Buchungen aller Kurse mit einer einzigen Abfrage zählen,
        # statt einmal pro Kurs (N+1-Problem, Einheit 3, Abschnitt 3.2.2)
        anzahl_pro_kurs = self.buchungen.count_aktive_pro_kurs()
        return [self._zu_dto(k, anzahl_pro_kurs.get(k.kurs_id, 0)) for k in self.kurse.find_all()]

    # von api.py kurs_abrufen (GET /api/kurse/{id}), vom Frontend nicht genutzt
    def nach_id(self, kurs_id: int) -> KursDTO:
        return self._zu_dto(self._laden(kurs_id))

    # KLICKPFAD: von api.py trainer_auflisten (GET /api/trainer) <- beim Laden der Seite
    def trainer_liste(self) -> list[str]:
        """Die fixen Trainer:innen des Studios (für das Dropdown im Formular)."""
        return list(TRAINER)

    # KLICKPFAD: von api.py kurs_erfassen (POST /api/kurse) <- «Speichern» (neuer Kurs)
    def erstellen(self, daten: KursDaten) -> KursDTO:
        self._pruefen(daten)
        # GR-4: ein Kurs in der Vergangenheit wäre nie buchbar
        if daten.startzeit <= datetime.now():
            raise StartzeitVergangenError("Die Startzeit muss in der Zukunft liegen.")
        # GR-8: Trainer:in darf zu dieser Zeit keinen anderen Kurs leiten
        self._pruefe_trainer_frei(daten)
        kurs = Kurs(
            titel=daten.titel.strip(),
            beschreibung=daten.beschreibung,
            trainer=daten.trainer.strip(),
            startzeit=daten.startzeit,
            dauer_min=daten.dauer_min,
            max_teilnehmende=daten.max_teilnehmende,
            nur_premium=daten.nur_premium,
        )
        self.kurse.save(kurs)
        self.db.commit()
        return self._zu_dto(kurs)

    # KLICKPFAD: von api.py kurs_aendern (PUT /api/kurse/{id}) <- «Bearbeiten» + «Speichern» (Kurs)
    def aendern(self, kurs_id: int, daten: KursDaten) -> KursDTO:
        kurs = self._laden(kurs_id)
        self._pruefen(daten)
        # GR-6: Kapazität nicht unter die Zahl der aktiven Buchungen senken
        aktive = self.buchungen.count_aktive(kurs_id)
        if daten.max_teilnehmende < aktive:
            raise KapazitaetZuKleinError(
                f"Es gibt bereits {aktive} aktive Buchungen. "
                f"Die maximale Teilnehmendenzahl darf nicht kleiner sein."
            )
        # GR-4: Eine neue Startzeit muss in der Zukunft liegen. Nur prüfen,
        # wenn sie geändert wird, damit z. B. der Titel eines vergangenen
        # Kurses noch korrigiert werden kann.
        if daten.startzeit != kurs.startzeit and daten.startzeit <= datetime.now():
            raise StartzeitVergangenError("Die Startzeit muss in der Zukunft liegen.")
        # GR-8: nur prüfen, wenn sich Trainer:in, Startzeit oder Dauer ändern
        if (daten.trainer.strip() != kurs.trainer or daten.startzeit != kurs.startzeit
                or daten.dauer_min != kurs.dauer_min):
            self._pruefe_trainer_frei(daten, ausser_kurs_id=kurs_id)
        # GR-3 auch beim Ändern: Kurs darf nicht «nur Premium» werden, solange
        # Mitglieder ohne Premium-Abo aktiv angemeldet sind
        if daten.nur_premium and not kurs.nur_premium:
            for buchung in kurs.buchungen:
                if (buchung.status == BuchungStatus.AKTIV
                        and buchung.mitglied.abo_typ != AboTyp.PREMIUM):
                    raise BasicBuchungenVorhandenError(
                        "Für diesen Kurs sind Mitglieder ohne Premium-Abo angemeldet. "
                        "Bitte diese Buchungen zuerst stornieren."
                    )
        kurs.titel = daten.titel.strip()
        kurs.beschreibung = daten.beschreibung
        kurs.trainer = daten.trainer.strip()
        kurs.startzeit = daten.startzeit
        kurs.dauer_min = daten.dauer_min
        kurs.max_teilnehmende = daten.max_teilnehmende
        kurs.nur_premium = daten.nur_premium
        self.kurse.save(kurs)
        self.db.commit()
        return self._zu_dto(kurs)

    # KLICKPFAD: von api.py kurs_loeschen (DELETE /api/kurse/{id}) <- «Löschen» (Kurs)
    def loeschen(self, kurs_id: int) -> None:
        kurs = self._laden(kurs_id)
        # GR-6: Löschen nur, wenn es nie eine Buchung gab (Historie bleibt erhalten)
        if kurs.buchungen:
            raise HatBuchungenError(
                "Der Kurs hat Buchungen und kann deshalb nicht gelöscht werden. "
                "Die Buchungshistorie bleibt erhalten."
            )
        self.kurse.delete(kurs)
        self.db.commit()

    # ---- intern ----

    def _laden(self, kurs_id: int) -> Kurs:
        kurs = self.kurse.find_by_id(kurs_id)
        if kurs is None:
            raise NichtGefunden(f"Kurs {kurs_id} nicht gefunden.")
        return kurs

    def _pruefen(self, daten: KursDaten) -> None:
        # Kursangebot des Studios. Das Formular bietet nur diese Werte an,
        # verbindlich geprüft wird aber hier, weil sich der Browser umgehen lässt.
        if daten.dauer_min not in ERLAUBTE_DAUERN_MIN:
            *vorne, letzte = [str(d) for d in ERLAUBTE_DAUERN_MIN]
            raise UngueltigeEingabe(f"Die Dauer muss {', '.join(vorne)} oder {letzte} Minuten betragen.")
        if not 1 <= daten.max_teilnehmende <= MAX_TEILNEHMENDE:
            raise UngueltigeEingabe(
                f"Die maximale Teilnehmendenzahl muss zwischen 1 und {MAX_TEILNEHMENDE} liegen."
            )
        if daten.trainer.strip() not in TRAINER:
            raise UngueltigeEingabe("Bitte eine Trainerin oder einen Trainer aus der Liste wählen.")

    def _pruefe_trainer_frei(self, daten: KursDaten, ausser_kurs_id: int | None = None) -> None:
        """GR-8: Eine Trainerin / ein Trainer kann nicht zwei Kurse leiten,
        die sich zeitlich überschneiden.

        Zwei Kurse überschneiden sich, wenn der eine beginnt, bevor der andere
        endet, und umgekehrt. Kurse direkt nacheinander (Ende = Beginn) sind erlaubt.
        ausser_kurs_id: beim Ändern den Kurs selbst nicht mit sich vergleichen.
        """
        beginn = daten.startzeit
        ende = beginn + timedelta(minutes=daten.dauer_min)
        for anderer in self.kurse.find_by_trainer(daten.trainer.strip()):
            if anderer.kurs_id == ausser_kurs_id:
                continue
            anderes_ende = anderer.startzeit + timedelta(minutes=anderer.dauer_min)
            if beginn < anderes_ende and anderer.startzeit < ende:
                raise TrainerBelegtError(
                    f"{daten.trainer.strip()} leitet bereits «{anderer.titel}» am "
                    f"{anderer.startzeit:%d.%m.%Y} von {anderer.startzeit:%H:%M} "
                    f"bis {anderes_ende:%H:%M} Uhr."
                )

    def _zu_dto(self, kurs: Kurs, aktive: int | None = None) -> KursDTO:
        """Entität -> DTO, inklusive Kennzahlen (GR-7).

        aktive kann mitgegeben werden, wenn die Anzahl schon bekannt ist
        (Kursliste); sonst wird sie für diesen einen Kurs abgefragt.
        """
        if aktive is None:
            aktive = self.buchungen.count_aktive(kurs.kurs_id)
        # max(..., 0): nie weniger als 0 freie Plätze anzeigen
        freie_plaetze = max(kurs.max_teilnehmende - aktive, 0)
        auslastung = round(aktive * 100 / kurs.max_teilnehmende)
        return KursDTO(
            kurs_id=kurs.kurs_id,
            titel=kurs.titel,
            beschreibung=kurs.beschreibung,
            trainer=kurs.trainer,
            startzeit=kurs.startzeit,
            dauer_min=kurs.dauer_min,
            max_teilnehmende=kurs.max_teilnehmende,
            nur_premium=kurs.nur_premium,
            aktive_buchungen=aktive,
            freie_plaetze=freie_plaetze,
            auslastung_prozent=auslastung,
            vergangen=ist_vergangen(kurs.startzeit, datetime.now()),
        )


# ======================================================================
# BuchungService
# ======================================================================

class BuchungService:
    def __init__(self, db: Session):
        self.db = db
        self.mitglieder = MitgliedRepository(db)
        self.kurse = KursRepository(db)
        self.buchungen = BuchungRepository(db)

    # KLICKPFAD: von api.py kurs_buchen (POST /api/buchungen) <- «Buchen»
    def buchen(self, mitglied_id: int, kurs_id: int) -> BuchungDTO:
        # Reihenfolge der Prüfungen: zuerst Mitglied und Kurs laden (404), denn
        # ohne sie lässt sich keine Regel prüfen. Danach die Regeln; die erste
        # verletzte Regel bricht mit ihrer Exception ab.
        mitglied = self.mitglieder.find_by_id(mitglied_id)
        if mitglied is None:
            raise NichtGefunden(f"Mitglied {mitglied_id} nicht gefunden.")
        kurs = self.kurse.find_by_id(kurs_id)
        if kurs is None:
            raise NichtGefunden(f"Kurs {kurs_id} nicht gefunden.")

        # GR-4: nur zukünftige Kurse sind buchbar
        if kurs.startzeit <= datetime.now():
            raise KursVorbeiError("Der Kurs hat bereits begonnen oder ist vorbei.")

        # GR-3: Premium-Kurse nur mit Premium-Abo
        if kurs.nur_premium and mitglied.abo_typ != AboTyp.PREMIUM:
            raise NurPremiumError("Dieser Kurs ist nur für Mitglieder mit Premium-Abo.")

        # GR-2: keine Doppelbuchung (stornierte Buchungen zählen nicht)
        if self.buchungen.find_aktive(mitglied_id, kurs_id) is not None:
            raise DoppelbuchungError("Das Mitglied hat diesen Kurs bereits gebucht.")

        # GR-1: Kapazität
        if self.buchungen.count_aktive(kurs_id) >= kurs.max_teilnehmende:
            raise KursAusgebuchtError("Der Kurs ist ausgebucht.")

        # Alle Regeln erfüllt: Buchung anlegen (Buchungszeit und Status AKTIV
        # setzt die Entität automatisch über ihre Default-Werte)
        buchung = Buchung(mitglied=mitglied, kurs=kurs)
        self.buchungen.save(buchung)  # INSERT per flush, buchung_id ist danach bekannt
        self.db.commit()  # erst jetzt ist die Buchung dauerhaft gespeichert
        return zu_buchung_dto(buchung)

    # KLICKPFAD: von api.py buchung_stornieren (DELETE /api/buchungen/{id}) <- «Stornieren»
    def stornieren(self, buchung_id: int) -> BuchungDTO:
        buchung = self.buchungen.find_by_id(buchung_id)
        if buchung is None:
            raise NichtGefunden(f"Buchung {buchung_id} nicht gefunden.")

        # Schon storniert: nichts tun. Dadurch ist die Operation idempotent,
        # ein wiederholter Aufruf hat keinen weiteren Effekt (Einheit 2, 2.2.4).
        if buchung.status == BuchungStatus.STORNIERT:
            return zu_buchung_dto(buchung)

        # GR-4: Stornierung nur bis 2 Stunden vor Kursbeginn
        if stornofrist_abgelaufen(buchung.kurs.startzeit, datetime.now()):
            raise StornofristAbgelaufenError(
                "Eine Stornierung ist nur bis 2 Stunden vor Kursbeginn möglich."
            )

        # Soft Delete: Status ändern statt löschen, die Historie bleibt erhalten
        buchung.status = BuchungStatus.STORNIERT
        self.buchungen.save(buchung)
        self.db.commit()
        return zu_buchung_dto(buchung)

    # KLICKPFAD: von api.py teilnehmende_eines_kurses (GET /api/kurse/{id}/buchungen)
    # <- «Teilnehmende» oder Übersicht im Tab «Buchungen»
    def fuer_kurs(self, kurs_id: int, nur_aktive: bool = True) -> list[BuchungDTO]:
        """Teilnehmendenliste eines Kurses."""
        if self.kurse.find_by_id(kurs_id) is None:
            raise NichtGefunden(f"Kurs {kurs_id} nicht gefunden.")
        return [zu_buchung_dto(b) for b in self.buchungen.find_by_kurs(kurs_id, nur_aktive)]

    # KLICKPFAD: von api.py buchungen_eines_mitglieds (GET /api/mitglieder/{id}/buchungen)
    # <- «Buchungen» (Mitglied) oder Übersicht im Tab «Buchungen»
    def fuer_mitglied(self, mitglied_id: int) -> list[BuchungDTO]:
        """Alle Buchungen eines Mitglieds (aktive und stornierte)."""
        if self.mitglieder.find_by_id(mitglied_id) is None:
            raise NichtGefunden(f"Mitglied {mitglied_id} nicht gefunden.")
        return [zu_buchung_dto(b) for b in self.buchungen.find_by_mitglied(mitglied_id)]


# ======================================================================
# Provider-Funktionen für die Dependency Injection (FastAPI Depends)
# ======================================================================
# Der Service Layer schreibt z. B.:
#     service: Annotated[KursService, Depends(get_kurs_service)]
# FastAPI erzeugt dann pro Request eine Session (get_db) und damit den Service.

def get_mitglied_service(db: Annotated[Session, Depends(get_db)]) -> MitgliedService:
    return MitgliedService(db)


def get_kurs_service(db: Annotated[Session, Depends(get_db)]) -> KursService:
    return KursService(db)


def get_buchung_service(db: Annotated[Session, Depends(get_db)]) -> BuchungService:
    return BuchungService(db)
