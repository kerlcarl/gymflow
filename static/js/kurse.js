// Bereich «Kurse»: anzeigen (inkl. Auslastung), erfassen, ändern, löschen (CRUD).

// Grösste Teilnehmendenzahl im Dropdown. Verbindlich prüft der Server
// (MAX_TEILNEHMENDE in app/business/services.py); hier nur für die Auswahl.
const MAX_TEILNEHMENDE = 30;

// Füllt das Dropdown «Max. Teilnehmende» mit den Zahlen 1 bis MAX_TEILNEHMENDE
function fuelleTeilnehmendeAuswahl() {
    const $select = $("#kurs-form [name=max_teilnehmende]");
    for (let i = 1; i <= MAX_TEILNEHMENDE; i++) {
        $("<option>").val(i).text(i).appendTo($select);
    }
}

// Lädt die fixen Trainer:innen vom Server und füllt das Dropdown.
// Die Liste steht nur im Business Layer, nicht zusätzlich im JavaScript.
// KLICKPFAD beim Laden der Seite (kein Klick nötig)
//   Präsentation  $(document).ready (unten) -> ladeTrainerAuswahl() -> API.trainer()
//   HTTP          GET /api/trainer
//   Service Layer api.py trainer_auflisten
//   Business      KursService.trainer_liste: gibt die feste Liste TRAINER zurück
//   Persistenz    keine! Die Trainer:innen stehen nicht in der Datenbank.
function ladeTrainerAuswahl() {
    API.trainer()
        .done(function (namen) {
            const $select = $("#kurs-form [name=trainer]");
            namen.forEach(function (name) {
                $("<option>").val(name).text(name).appendTo($select);
            });
        })
        .fail(zeigeFehler);
}

// Setzt den Wert eines Dropdowns. Gibt es den Wert in der Liste nicht
// (z. B. ein älterer Kurs mit 45 Minuten), bleibt «Bitte wählen» stehen,
// damit nicht still ein anderer Wert gespeichert wird.
function waehleWert($select, wert) {
    const vorhanden = $select.find("option[value='" + wert + "']").length > 0;
    $select.val(vorhanden ? String(wert) : "");
}

// KLICKPFAD Tab «Kurse»
//   Präsentation  main.js zeigeBereich("kurse") -> ladeKurse() -> API.kurse() in api.js
//   HTTP          GET /api/kurse
//   Service Layer api.py kurse_auflisten
//   Business      KursService.alle: berechnet freie Plätze, Auslastung, vergangen (GR-7)
//   Persistenz    KursRepository.find_all + BuchungRepository.count_aktive_pro_kurs
//                 (SELECT ... GROUP BY kurs_id) -> Tabellen kurs, buchung
//   Zurück        Liste als JSON -> zeigeKurse() baut die Tabelle mit Auslastungsbalken
function ladeKurse() {
    API.kurse()
        .done(zeigeKurse)
        .fail(zeigeFehler);
}

// Balken für die Auslastung (GR-7, vom Server berechnet)
function auslastungsBalken(k) {
    const $balken = $("<div class='balken'>").append(
        $("<div class='balken-fuellung'>").css("width", k.auslastung_prozent + "%")
    );
    if (k.freie_plaetze === 0) {
        $balken.addClass("voll");
    } else if (k.auslastung_prozent >= 75) {
        $balken.addClass("fast-voll");
    }
    const text = k.aktive_buchungen + " / " + k.max_teilnehmende +
        (k.freie_plaetze === 0 ? " · ausgebucht" : " · " + k.freie_plaetze + " frei");
    return $("<div class='auslastung'>").append($balken).append($("<small>").text(text));
}

function zeigeKurse(kurse) {
    const $tabelle = $("#kurs-tabelle").empty();
    if (kurse.length === 0) {
        $tabelle.append($("<tr>").append($("<td colspan='6' class='leer'>").text("Noch keine Kurse erfasst.")));
        return;
    }
    kurse.forEach(function (k) {
        const $titel = $("<td>").append($("<strong>").text(k.titel));
        if (k.nur_premium) {
            $titel.append(" ").append($("<span class='badge premium'>").text("Premium"));
        }
        if (k.vergangen) {
            $titel.append(" ").append($("<span class='badge vergangen'>").text("Vorbei"));
        }
        if (k.beschreibung) {
            $titel.append($("<div class='nebentext'>").text(k.beschreibung));
        }
        $("<tr>")
            .toggleClass("vergangen", k.vergangen)
            .append($("<td>").text(formatDatumZeit(k.startzeit)))
            .append($titel)
            .append($("<td>").text(k.trainer))
            .append($("<td>").text(k.dauer_min + " Min."))
            .append($("<td>").append(auslastungsBalken(k)))
            .append($("<td class='zeilen-aktionen'>")
                // Die drei Buttons jeder Zeile; KLICKPFAD siehe zeigeBuchungenVon (buchungen.js),
                // bearbeiteKurs und loescheKurs (in dieser Datei)
                .append(aktionsButton("Teilnehmende", "", function () { zeigeBuchungenVon("kurs", k.kurs_id); }))
                .append(aktionsButton("Bearbeiten", "", function () { bearbeiteKurs(k); }))
                .append(aktionsButton("Löschen", "gefahr", function () { loescheKurs(k); })))
            .appendTo($tabelle);
    });
}

function oeffneKursFormular(titel) {
    $("#kurs-form-titel").text(titel);
    $("#kurs-form").prop("hidden", false).find("[name=titel]").focus();
}

function schliesseKursFormular() {
    $("#kurs-form").prop("hidden", true)[0].reset();
    $("#kurs-form [name=kurs_id]").val("");
}

// KLICKPFAD «Bearbeiten» in einer Kurszeile: KEIN Aufruf an den Server.
// Füllt nur das Formular mit den Werten aus der geladenen Liste (k).
function bearbeiteKurs(k) {
    const $form = $("#kurs-form");
    $form.find("[name=kurs_id]").val(k.kurs_id);
    $form.find("[name=titel]").val(k.titel);
    waehleWert($form.find("[name=trainer]"), k.trainer);
    $form.find("[name=startzeit]").val(k.startzeit.substring(0, 16));  // Format für datetime-local
    waehleWert($form.find("[name=dauer_min]"), k.dauer_min);
    waehleWert($form.find("[name=max_teilnehmende]"), k.max_teilnehmende);
    $form.find("[name=nur_premium]").prop("checked", k.nur_premium);
    $form.find("[name=beschreibung]").val(k.beschreibung || "");
    oeffneKursFormular("Kurs bearbeiten");
}

// KLICKPFAD «Speichern» im Kursformular
//   Präsentation  #kurs-form (index.html) -> submit -> speichereKurs()
//                 -> API.kursErfassen() bzw. API.kursAendern() in api.js
//   HTTP          POST /api/kurse (neu) bzw. PUT /api/kurse/{id} (ändern)
//   Service Layer api.py kurs_erfassen bzw. kurs_aendern (KursRequest in messages.py)
//   Business      KursService.erstellen bzw. aendern (services.py):
//                 Kursangebot (Dauer 30/60/90, 1-30 Plätze, Trainer aus Liste) -> 400
//                 GR-4 Startzeit in der Zukunft, GR-8 Trainer:in frei -> 409
//                 beim Ändern zusätzlich GR-6 (Kapazität) und GR-3 (nur Premium)
//   Persistenz    KursRepository.find_by_trainer, save + commit -> INSERT/UPDATE kurs
//   Zurück        201/200 -> .done: Meldung, Liste neu laden | Fehler -> .fail(zeigeFehler)
function speichereKurs(event) {
    event.preventDefault();
    const $form = $("#kurs-form");
    if (!formularGueltig($form)) {
        return;
    }
    const felder = formularDaten($form);
    const id = felder.kurs_id;
    // Werte in die Typen umwandeln, welche die REST-Schnittstelle erwartet
    const daten = {
        titel: felder.titel,
        trainer: felder.trainer,
        // Lokalzeit ohne Zeitzone senden (kein toISOString(), das würde nach UTC umrechnen)
        startzeit: felder.startzeit,
        dauer_min: parseInt(felder.dauer_min, 10),
        max_teilnehmende: parseInt(felder.max_teilnehmende, 10),
        nur_premium: $form.find("[name=nur_premium]").is(":checked"),
        beschreibung: felder.beschreibung || null
    };

    const anfrage = id ? API.kursAendern(id, daten) : API.kursErfassen(daten);
    anfrage
        .done(function (k) {
            zeigeErfolg("Kurs «" + k.titel + "» gespeichert.");
            schliesseKursFormular();
            ladeKurse();
        })
        .fail(zeigeFehler);
}

// KLICKPFAD «Löschen» in einer Kurszeile
//   Präsentation  aktionsButton("Löschen") in zeigeKurse() -> loescheKurs()
//                 -> confirm(...) -> API.kursLoeschen() in api.js
//   HTTP          DELETE /api/kurse/{id}
//   Service Layer api.py kurs_loeschen
//   Business      KursService.loeschen: GR-6, nur ohne Buchungen (sonst 409)
//   Persistenz    KursRepository.delete + commit -> DELETE FROM kurs
function loescheKurs(k) {
    if (!confirm("Kurs «" + k.titel + "» wirklich löschen?")) {
        return;
    }
    API.kursLoeschen(k.kurs_id)
        .done(function () {
            zeigeErfolg("Kurs gelöscht.");
            ladeKurse();
        })
        .fail(zeigeFehler);
}

$(document).ready(function () {
    Ansichten.kurse = ladeKurse;
    fuelleTeilnehmendeAuswahl();
    ladeTrainerAuswahl();

    // KLICKPFAD «+ Neuer Kurs»: KEIN Aufruf an den Server, öffnet nur das
    // leere Formular. Gespeichert wird erst mit «Speichern» (speichereKurs).
    $("#kurs-neu").on("click", function () {
        schliesseKursFormular();
        oeffneKursFormular("Neuer Kurs");
    });
    $("#kurs-form").on("submit", speichereKurs);
    $("#kurs-form .abbrechen").on("click", schliesseKursFormular);
});
