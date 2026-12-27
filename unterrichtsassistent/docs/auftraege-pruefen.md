# Arbeitsaufträge auf Verständlichkeit prüfen

Regel (Lehrkraft 27.12.2026): Jede Aufgabe ist so ausführlich formuliert, dass jemand im Notenbereich 3 bis 4 sie allein bearbeiten kann. Maßstab
für den Wortlaut ist ein Mensch ohne Kenntnis des Fachs: Er kann die Aufgabe vielleicht nicht lösen, versteht aber genau, was er tun soll.

## Sieben Kriterien

| Nr. | Kriterium | Unklar | Klar |
|---|---|---|---|
| 1 | **Worauf:** Der Auftrag nennt, worauf geprüft, verglichen oder eingeteilt wird. | „Untersuche jeden Satz mit Tabelle 2.“ | „Untersuche, welche Sätze fachlich richtig und welche falsch sind.“ |
| 2 | **Fundort:** Er nennt, wo die Angaben stehen (Tabelle 2, Rollenkarte, Text oben). | „Nutze die Tabelle.“ (es gibt zwei) | „Nutze die Standardpotenziale aus Tabelle 2.“ |
| 3 | **Ergebnis:** Man weiß, wie die fertige Antwort aussieht (Wort, Satz, Rechnung, Zeichnung) und wie viel verlangt ist. | „Vergleiche beide Stoffe.“ | „Nenne zwei Unterschiede und eine Gemeinsamkeit.“ |
| 4 | **Tabelle:** Der Auftrag führt die Tabelle ein und sagt, was in jede leere Spalte gehört. | Tabelle ohne Erwähnung | „Trage in die Tabelle ein, …“ |
| 5 | **Köpfe:** Spalten- und Zeilenköpfe benutzen die Wörter des Auftrags und passen zu dem, was man einträgt. Aus Sicht eines Menschen gelesen ergibt „Zeilentext + Spaltenkopf“ eine Frage, auf die der Eintrag antwortet. | „Ziel \| Vorgehen“ | „Situation \| rechnen, messen oder KI fragen?“ |
| 6 | **Begriffe:** Wörter, die keine Fachbegriffe des Fachs sind (Sachaussage, Kriterium, gewichten), werden an der Stelle erklärt, an der man sie braucht, am besten mit einem Beispiel. Eine Erklärung auf einem anderen Blatt genügt nicht. | „Sachaussage oder Wertaussage?“ | „Eine Sachaussage kann man prüfen, z. B. …“ |
| 7 | **Bezug:** Wörter wie „sie“, „beide“, „das Ergebnis“ haben genau eine mögliche Bedeutung. Der Auftrag lässt nur eine Lesart zu. | „Vergleiche sie damit.“ | „Vergleiche deine Spannung aus a) mit dem Messwert.“ |

Ausführlich heißt vollständig, nicht lang: kurze Sätze, je Satz eine Anweisung (Sprachregeln des Fach-Repos). Hilfen zum Lösungsweg gehören weiter in den Tipp.

## Zwei Prüfungen

1. **Skript** `python3 tools/pruefe_auftraege.py <blatt.md>`: findet ohne KI, was sich durch Wortvergleich erkennen lässt (Kriterien 1, 2, 4, 5).
   Hinweisliste, kein Fehler: Manche Treffer sind in Ordnung.
2. **Leseprobe** durch das stärkste verfügbare Sprachmodell (Kriterien 1 bis 7). `python3 tools/pruefe_auftraege.py --leseprobe ORDNER <blatt.md> …`
   schreibt je Blatt den Text aus Sicht der Lernenden (ohne Lösungen und Lehrkraft-Teile). Der Prüfagent bekommt nur diesen Ordner und den Auftrag unten,
   nicht das Repo. Er löst die Aufgaben **nicht**: Wer löst, errät den Sinn und übersieht die Lücke im Wortlaut.

## Prüfauftrag für die Leseprobe (wörtlich übergeben)

> Du bist ein Mensch, der von diesem Schulfach keine Ahnung hat. Du liest langsam, im Zeugnis stehst du zwischen 3 und 4, und niemand hilft dir. Lies die
> genannten Aufgaben. **Löse sie nicht** und benutze kein Fachwissen, auch wenn du die Lösung siehst. Prüfe nur, ob der Wortlaut dir sagt, was du tun sollst.
> `____` ist ein leeres Feld zum Ausfüllen, `[Schreibfeld]` ein leeres Kästchenfeld. Die „Individuelle Übung“ liegt als eigenes Blatt vor dir;
> auf das übrige Arbeitsblatt darfst du nur zurückgreifen, wenn die Aufgabe es ausdrücklich nennt.
>
> Beantworte für jeden Arbeitsauftrag (jede Teilaufgabe, jeden Satz mit einer Anweisung) der Reihe nach, nur mit Wörtern aus dem Blatt:
> 1. Was genau soll ich prüfen, vergleichen, einteilen oder angeben? Steht da, **worauf** ich achten soll?
> 2. Wo stehen die Angaben, die ich brauche? Ist die Stelle eindeutig genannt?
> 3. Wie sieht meine fertige Antwort aus, und wann bin ich fertig?
> 4. Bei einer Tabelle: Lies jede Zeile mit jedem leeren Spaltenkopf als Frage vor. Ergibt sie Sinn, und ist klar, welche Art von Eintrag passt?
>    Kommen die Wörter der Köpfe im Auftrag vor?
> 5. Welche Wörter, die **keine** Fachbegriffe des Fachs sind, müsste mir jemand erklären? Fachbegriffe des Fachs selbst sind kein Befund.
> 6. Gibt es eine zweite vernünftige Lesart? Schreib sie wörtlich auf.
>
> Alles, was du dir **dazudenken** musstest, ist eine Lücke im Auftrag. Melde sie, auch wenn du richtig geraten hättest. Melde aber nichts, was der
> Wortlaut klar sagt, und nicht, dass eine Aufgabe fachlich schwer ist.
> Urteil je Teilaufgabe: **klar** / **stolpert** (man kommt nach nochmaligem Lesen darauf) / **unklar** (man fängt falsch an oder gar nicht).
> Bericht je Teilaufgabe eine Zeile: Blatt, Aufgabe, Urteil, Kriterium (Worauf, Fundort, Ergebnis, Tabelle, Köpfe, Begriffe, Bezug), Zitat, was fehlt,
> neuer Wortlaut. Bei „klar“ nur Blatt, Aufgabe, Urteil.

## Erfahrung mit der Leseprobe (27.12.2026)

15 Blätter mit je 66 Teilaufgaben, alte und überarbeitete Fassung gemischt auf zwei Ordner, die Prüfer wussten nichts davon. Von 18 Aufträgen, die nach der
Rückmeldung der Lehrkraft geändert worden waren, beanstandete Claude Fable 5.2 in der alten Fassung 16, Claude Opus 5.6 (Effort high) 15. Beide lagen
in 91 % der Fälle gleich (klar oder nicht klar); Opus urteilte strenger. Beide lobten die Tabelle „Ziel | Vorgehen“, die die Lehrkraft nicht
verstanden hatte: Die Leseprobe findet viel, ersetzt aber den Blick eines Menschen nicht. Je Blatt ein Durchgang, dann einarbeiten; ein weiterer
Durchgang findet immer noch etwas. Umsetzen, was eine Angabe ergänzt oder eine zweite Lesart ausschließt, nicht jede Umformulierung.
