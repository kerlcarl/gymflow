// Start der Anwendung und Navigation zwischen den Bereichen ohne Neuladen
// der Seite. Wird als letzte Datei geladen (siehe index.html), damit alle
// Bereiche ihre Ladefunktion schon in «Ansichten» eingetragen haben.

// ------------------------------------------------------------------ Navigation

// KLICKPFAD Tab «Mitglieder» / «Kurse» / «Buchungen» (oben in der Kopfzeile)
//   Klick auf .tab (unten) -> zeigeBereich(ziel): blendet den Bereich ein und
//   ruft Ansichten[ziel]() auf, also ladeMitglieder, ladeKurse bzw.
//   ladeBuchungsbereich. Erst diese Funktionen fragen den Server an.
function zeigeBereich(ziel) {
    $(".tab").removeClass("active");
    $(".tab[data-target='" + ziel + "']").addClass("active");
    $(".view").removeClass("active");
    $("#" + ziel).addClass("active");
    // Daten beim Wechsel neu laden, damit sie aktuell sind
    if (Ansichten[ziel]) {
        Ansichten[ziel]();
    }
}

$(document).ready(function () {
    $(".tab").on("click", function () {
        zeigeBereich($(this).data("target"));
    });

    // Startansicht laden
    zeigeBereich("mitglieder");
});
