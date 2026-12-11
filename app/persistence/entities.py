"""Domain Entities: die SQLAlchemy-Modellklassen von GymFlow.

Jede Klasse entspricht einer Tabelle, jedes Attribut mit mapped_column
einer Spalte (siehe ER-Diagramm in der Projektbeschreibung, Abbildung 2).

Die m:n-Beziehung "Mitglied bucht Kurs" ist über die Entität Buchung
aufgelöst, weil die Beziehung eigene Attribute hat (Buchungszeit, Status):

    Mitglied 1 --- n Buchung n --- 1 Kurs
"""
import enum
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base


# Enums: nur diese Werte sind erlaubt. In der Tabelle steht der Name als Text
# ("BASIC"), im Python-Code arbeitet man mit AboTyp.BASIC statt mit Strings.
class AboTyp(enum.Enum):
    BASIC = "BASIC"
    PREMIUM = "PREMIUM"


class BuchungStatus(enum.Enum):
    AKTIV = "AKTIV"
    STORNIERT = "STORNIERT"


# Mapped[...] gibt den Python-Typ des Attributs an, mapped_column(...) die
# Spalte in der Tabelle (SQL-Typ, NOT NULL, Primärschlüssel, Default ...).
class Mitglied(Base):
    __tablename__ = "mitglied"

    mitglied_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vorname: Mapped[str] = mapped_column(String(50), nullable=False)
    nachname: Mapped[str] = mapped_column(String(50), nullable=False)
    # unique=True: die Datenbank selbst verhindert doppelte E-Mail-Adressen
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    geburtsdatum: Mapped[date] = mapped_column(Date, nullable=False)
    abo_typ: Mapped[AboTyp] = mapped_column(Enum(AboTyp), nullable=False, default=AboTyp.BASIC)
    # default=date.today (ohne Klammern): die Funktion wird bei jedem INSERT
    # neu aufgerufen, nicht nur einmal beim Programmstart
    eintrittsdatum: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)

    # 1:n zu Buchung. Bewusst ohne cascade-Löschen: Buchungen werden nie
    # mitgelöscht, damit die Historie erhalten bleibt. Mitglieder mit
    # Buchungen lässt der Business Layer gar nicht löschen (GR-6); würde
    # es trotzdem versucht, scheitert es an mitglied_id NOT NULL.
    buchungen: Mapped[list["Buchung"]] = relationship(back_populates="mitglied")

    def __repr__(self) -> str:
        return f"<Mitglied {self.mitglied_id} {self.vorname} {self.nachname}>"


class Kurs(Base):
    __tablename__ = "kurs"

    kurs_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    titel: Mapped[str] = mapped_column(String(80), nullable=False)
    beschreibung: Mapped[str | None] = mapped_column(Text, nullable=True)
    trainer: Mapped[str] = mapped_column(String(80), nullable=False)
    startzeit: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    dauer_min: Mapped[int] = mapped_column(Integer, nullable=False)
    max_teilnehmende: Mapped[int] = mapped_column(Integer, nullable=False)
    nur_premium: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # 1:n zu Buchung, ebenfalls ohne cascade-Löschen (siehe Mitglied)
    buchungen: Mapped[list["Buchung"]] = relationship(back_populates="kurs")

    def __repr__(self) -> str:
        return f"<Kurs {self.kurs_id} {self.titel} {self.startzeit:%d.%m.%Y %H:%M}>"


class Buchung(Base):
    __tablename__ = "buchung"

    buchung_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Fremdschlüssel auf die beiden Tabellen
    mitglied_id: Mapped[int] = mapped_column(ForeignKey("mitglied.mitglied_id"), nullable=False)
    kurs_id: Mapped[int] = mapped_column(ForeignKey("kurs.kurs_id"), nullable=False)
    buchungszeit: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    status: Mapped[BuchungStatus] = mapped_column(
        Enum(BuchungStatus), nullable=False, default=BuchungStatus.AKTIV
    )

    # n:1 zurück zu Mitglied und Kurs (buchung.mitglied, buchung.kurs)
    mitglied: Mapped["Mitglied"] = relationship(back_populates="buchungen")
    kurs: Mapped["Kurs"] = relationship(back_populates="buchungen")

    def __repr__(self) -> str:
        return f"<Buchung {self.buchung_id} M{self.mitglied_id} K{self.kurs_id} {self.status.value}>"
