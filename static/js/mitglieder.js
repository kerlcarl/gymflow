// Bereich «Mitglieder»: anzeigen, suchen, erfassen, ändern, löschen (CRUD).
//
// Gleicher Aufbau wie kurse.js:
//   lade...()      Daten per AJAX vom Server holen (API-Objekt aus api.js)
//   zeige...()     aus dem JSON die Tabellenzeilen bauen
//   bearbeite...() Formular mit den Werten einer Zeile füllen
//   speichere...() Formular absenden: POST (neu) oder PUT (ändern)
//   loesche...()   nach Rückfrage DELETE senden
// Nach jeder Änderung wird die Liste neu geladen, damit sie dem Stand der
// Datenbank entspricht.

// KLICKPFAD Tab «Mitglieder» / Tippen ins Suchfeld
//   Präsentation  main.js zeigeBereich("mitglieder") bzw. Suchfeld (unten)
//                 -> ladeMitglieder() -> API.mitglieder() in api.js
//   HTTP          GET /api/mitglieder?suche=...
//   Service Layer api.py mitglieder_auflisten
//   Business      MitgliedService.alle (services.py)
//   Persistenz    MitgliedRepository.find_all (SELECT mit ilike) -> Tabelle mitglied
//   Zurück        Liste als JSON -> zeigeMitglieder() baut die Tabelle
function ladeMitglieder() {
    API.mitglieder($("#mitglied-suche").val().trim())
        .done(zeigeMitglieder)  // Erfolg (200): bekommt die Liste als JS-Objekte
        .fail(zeigeFehler);     // Fehler: zeigt "detail" aus der Antwort an
}

function zeigeMitglieder(mitglieder) {
    const $tabelle = $("#mitglied-tabelle").empty();
    if (mitglieder.length === 0) {
        $tabelle.append($("<tr>").append($("<td colspan='6' class='leer'>").text("Keine Mitglieder gefunden.")));
        return;
    }
    mitglieder.forEach(function (m) {
        // .text() statt HTML-Strings: Eingaben werden nie als HTML interpretiert
        const $abo = $("<span class='badge'>").text(m.abo_typ === "PREMIUM" ? "Premium" : "Basic");
        if (m.abo_typ === "PREMIUM") {
            $abo.addClass("premium");
        }
        $("<tr>")
            .append($("<td>").text(m.vorname + " " + m.nachname))
            .append($("<td>").text(m.email))
            .append($("<td>").text(m.alter))
            .append($("<td>").append($abo))
            .append($("<td>").text(formatDatum(m.eintrittsdatum)))
            .append($("<td class='zeilen-aktionen'>")
                // Die drei Buttons jeder Zeile; KLICKPFAD siehe zeigeBuchungenVon (buchungen.js),
                // bearbeiteMitglied und loescheMitglied (in dieser Datei)
                .append(aktionsButton("Buchungen", "", function () { zeigeBuchungenVon("mitglied", m.mitglied_id); }))
                .append(aktionsButton("Bearbeiten", "", function () { bearbeiteMitglied(m); }))
                .append(aktionsButton("Löschen", "gefahr", function () { loescheMitglied(m); })))
            .appendTo($tabelle);
    });
}

function oeffneMitgliedFormular(titel) {
    $("#mitglied-form-titel").text(titel);
    $("#mitglied-form").prop("hidden", false).find("[name=vorname]").focus();
}

function schliesseMitgliedFormular() {
    $("#mitglied-form").prop("hidden", true)[0].reset();
    $("#mitglied-form [name=mitglied_id]").val("");
}

// KLICKPFAD «Bearbeiten» in einer Mitgliederzeile: KEIN Aufruf an den Server.
// Die Werte kommen aus der bereits geladenen Liste (m) und werden nur ins
// Formular geschrieben. Erst «Speichern» schickt etwas (siehe unten).
function bearbeiteMitglied(m) {
    const $form = $("#mitglied-form");
    $form.find("[name=mitglied_id]").val(m.mitglied_id);
    $form.find("[name=vorname]").val(m.vorname);
    $form.find("[name=nachname]").val(m.nachname);
    $form.find("[name=email]").val(m.email);
    $form.find("[name=geburtsdatum]").val(m.geburtsdatum);
    $form.find("[name=abo_typ]").val(m.abo_typ);
    oeffneMitgliedFormular("Mitglied bearbeiten");
}

// KLICKPFAD «Speichern» im Mitgliederformular
//   Präsentation  #mitglied-form (index.html) -> submit -> speichereMitglied()
//                 -> API.mitgliedErfassen() bzw. API.mitgliedAendern() in api.js
//   HTTP          POST /api/mitglieder (neu) bzw. PUT /api/mitglieder/{id} (ändern)
//   Service Layer api.py mitglied_erfassen bzw. mitglied_aendern
//                 (MitgliedRequest in messages.py prüft Pflichtfelder -> sonst 422)
//   Business      MitgliedService.erstellen bzw. aendern (services.py):
//                 GR-5 Mindestalter 16, E-Mail eindeutig; GR-3 beim Herabstufen auf Basic
//   Persistenz    MitgliedRepository.find_by_email, save + commit -> INSERT/UPDATE mitglied
//   Zurück        201/200 -> .done: Meldung, Formular zu, Liste neu laden
//                 409/400/422 -> .fail(zeigeFehler) in allgemein.js
function speichereMitglied(event) {
    event.preventDefault();  // Formular nicht klassisch absenden (kein Neuladen der Seite)
    const $form = $("#mitglied-form");
    if (!formularGueltig($form)) {
        return;
    }
    const daten = formularDaten($form);
    const id = daten.mitglied_id;
    delete daten.mitglied_id;  // gehört in die URL, nicht in den Body

    // Verstecktes Feld mitglied_id: leer = neues Mitglied (POST), sonst ändern (PUT)
    const anfrage = id ? API.mitgliedAendern(id, daten) : API.mitgliedErfassen(daten);
    anfrage
        .done(function (m) {
            zeigeErfolg("Mitglied " + m.vorname + " " + m.nachname + " gespeichert.");
            schliesseMitgliedFormular();
            ladeMitglieder();
        })
        .fail(zeigeFehler);
}

// KLICKPFAD «Löschen» in einer Mitgliederzeile
//   Präsentation  aktionsButton("Löschen") in zeigeMitglieder() -> loescheMitglied()
//                 -> confirm(...) -> API.mitgliedLoeschen() in api.js
//   HTTP          DELETE /api/mitglieder/{id}
//   Service Layer api.py mitglied_loeschen
//   Business      MitgliedService.loeschen: GR-6, nur ohne Buchungen (sonst 409)
//   Persistenz    MitgliedRepository.delete + commit -> DELETE FROM mitglied
//   Zurück        204 (ohne Inhalt) -> Meldung, Liste neu laden
function loescheMitglied(m) {
    if (!confirm("Mitglied " + m.vorname + " " + m.nachname + " wirklich löschen?")) {
        return;
    }
    API.mitgliedLoeschen(m.mitglied_id)
        .done(function () {
            zeigeErfolg("Mitglied gelöscht.");
            ladeMitglieder();
        })
        .fail(zeigeFehler);
}

// Läuft, sobald die Seite geladen ist: Ereignisse an die Buttons binden
$(document).ready(function () {
    // Eintrag in die Liste aus allgemein.js: main.js ruft das beim Tab-Wechsel auf
    Ansichten.mitglieder = ladeMitglieder;

    // KLICKPFAD «+ Neues Mitglied»: KEIN Aufruf an den Server, öffnet nur das
    // leere Formular. Gespeichert wird erst mit «Speichern» (speichereMitglied).
    $("#mitglied-neu").on("click", function () {
        schliesseMitgliedFormular();
        oeffneMitgliedFormular("Neues Mitglied");
    });
    $("#mitglied-form").on("submit", speichereMitglied);
    $("#mitglied-form .abbrechen").on("click", schliesseMitgliedFormular);

    // Suche: kurz nach der letzten Eingabe neu laden (250 ms warten, damit
    // nicht bei jedem Tastendruck eine Anfrage an den Server geht)
    let suchTimer = null;
    $("#mitglied-suche").on("input", function () {
        clearTimeout(suchTimer);
        suchTimer = setTimeout(ladeMitglieder, 250);
    });
});
