# Statistiche di squadre e giocatori dagli eventi (idea di Andrea, 5/12/2026)

Parole di Andrea: «From this kind of events, you can gather all the data to create statistics about teams. So how many
points they won, how many points they lost, and so on. And we can move this behavior to individual events. So at the end
of the event, we can have statistics of all the players, and then we can also add them to our archive to create a wider
database with more data about the players.»

Stato: idea, in attesa delle scelte di Andrea (formato del database, quali statistiche, cosa pubblicare).

Prova fatta sui dati dell'Atlantic Cup (live/atlantic/dati.json, 6 Sprint): punti fatti e subiti per squadra (USA 97-71)
e per giocatore (miglior differenza Maddox +13, Munro +12). Il Relay ha solo il totale (49-42 scelto da Andrea):
i punteggi per rotazione non sono stati raccolti.

## Decisioni di Andrea (5/12/2026, circa 02:10)
1. «A + B when we get enough data»: database in file nel repo (A); Google Sheet (B) quando i dati bastano.
   Da confermare: se B vuol dire il foglio Google o la pagina con database (C).
2. Statistiche: base (partite, game, punti vinti e persi, differenza) + medaglie + scontri diretti; chiede proposte di altre statistiche.
3. Pubblicare le statistiche: sì (formato da proporre, 3 proposte).
4. Recupero dati: «Gather all 2026 data». Da chiarire quali circuiti.

Ordine proposto (un pezzo alla volta): schema e nomi standard; Atlantic Cup come primo evento; recupero 2026 un circuito
alla volta con doppia fonte; statistiche extra scelte; grafica di pubblicazione (3 proposte); foglio Google.

## Idea di Andrea: ranking mondiale PickleballSpot (5/12/2026, circa 02:20)
Parole di Andrea: «we can declare the best player in the world ... create a coefficient based on the player DPR first, and
then an average of all the DPR ... of the players who the player we are analyzing has played against, and so we can create
a global ranking based on the game win, the level of the game win, the game won, the average level of the game won, the
amount of matches played, and its DPR.» (DPR = DUPR.)
Mio parere dato in chat: idea valida (forza del calendario, come RPI/KenPom; nessun ranking unico tra PPA, APP e MLP);
attenzioni: DUPR conta già gli avversari (doppio conteggio), doppio = credito da dividere col partner, copertura dati e
accesso ai rating DUPR da verificare, pesi arbitrari attaccabili. Proposte: A indice pesato, B rating tipo Glicko-2
partito dal DUPR, C ibrido (B + componenti mostrate). Raccomandata C. In attesa della scelta.
Base già esistente: ranking DUPR Europa trimestrale (reference_ranking_dupr_europa_metodo.md).

## Decisioni di Andrea (5/12/2026, circa 02:25)
- Copertura dati 2026: «Every tournament worldwide» (tutti i tornei pro del mondo).
- Pacchetti di statistiche: A (forma e pressione), B (partner), C (ranking nostro) tutti.
- Archivio: «A + activate C when we have enough data» = file nel repo ora, pagina online con database quando i dati bastano
  (il foglio Google non è più nominato).
- Ancora aperto: il metodo del ranking (A indice pesato, B Glicko-2 dal DUPR, C ibrido; raccomandato C).

## Idea di Andrea: area riservata dei giocatori (5/12/2026, circa 02:30)
Parole di Andrea: «Once we create the player profile on PickleballSpot, when we get enough data, then we can give the
player access to their profile in a reserved area, a private area, where they can download some assets like stories or
post assets and post them on their social networks ... in the stories we will place the PickleballSpot logo ... with a lot
of visibility we can get maybe some sponsors that could be interested in having visibility in the players' assets.»
Mio parere in chat: modello valido (come Strava, Spotify Wrapped, UTR: il giocatore condivide e porta pubblico);
da risolvere: verifica dell'identità, GDPR e consenso, diritti delle foto (solo foto di Andrea o con licenza), spazio
sponsor nei template (layout spazi A/B/C), misura del traffico (link tracciati). È lavoro del sito: va alla chat SITO WEB
quando arriva il suo turno. Posizione nel piano: dopo il database e i profili.

## Decisioni di Andrea sull'area riservata (5/12/2026, circa 02:35)
1. Accesso: il giocatore lo chiede, Andrea modera a mano ogni richiesta.
2. Privacy (GDPR): ok.
3. Foto: grafiche con le nostre foto; in più un flusso in cui il giocatore manda foto sue (di sé), spunta una casella
   con un modulo-contratto in cui dichiara di avere i diritti sulle foto e ce ne concede l'uso, prendendosi la responsabilità.
   Poi io propongo grafiche con quelle foto, Andrea le approva, il giocatore riceve una mail da PickleballSpot
   ("nuove grafiche disponibili") e le pubblica. In futuro app mobile con notifica push ("nuovo asset da pubblicare").
   Mio avviso dato in chat: la dichiarazione del giocatore sposta la responsabilità verso di lui ma non ci protegge del
   tutto da chi ha scattato la foto (il fotografo può chiedere a noi; noi possiamo poi rivalerci sul giocatore): servono
   testo del contratto rivisto da un legale, nome del fotografo nel modulo, procedura di rimozione rapida.

## Metodo del ranking scelto da Andrea (5/12/2026, circa 02:40): C, ibrido
Rating tipo Glicko-2 con partenza dal DUPR che decide l'ordine; accanto a ogni nome le componenti (vittorie, vittorie
contro la top 20, livello medio degli avversari, game vinti, partite giocate); soglia minima di partite; metodo pubblicato.
Prossimo passo: documento del metodo (Google Doc su Drive) da far approvare ad Andrea, poi schema dati e primo evento.

## Correzione di Andrea al metodo (5/12/2026, circa 02:45): il DUPR del giocatore non conta
Parole di Andrea: «Maybe the player DPR should be unhelpful, because it doesn't matter if it's a 7 DPR or if it's a 3 DPR.
If he plays against 7 DPR's players 100 times, he will be the best player, a prescindere da his DPR.»
Applicazione: il rating nasce solo dai risultati contro gli avversari, tutti partono uguali (niente partenza dal DUPR);
il livello degli avversari si misura col nostro rating, non col loro DUPR. Il DUPR resta solo come dato mostrato nel
profilo. Le partite giocate non danno punti da sole: riducono l'incertezza del rating (servono vittorie, non presenze).

## Nuova indicazione di Andrea (5/12/2026, circa 02:50): due ranking, il DUPR si usa
Parole di Andrea: «regardless all the rules we already put down, we have to use the DPR, because in a kind of ranking we
can start every year with a 0, and the more a player play, the more they raise ... ranking. Okay, so if you don't play,
you take 0 points. Then with UPR we could create another one kind of ranking where a variable could be the difference
between the player DPR and the opponent's DPR, and then with that difference create a multiplication ... ranking.»
Come l'ho capita:
1. Ranking stagionale (tipo Race): tutti a 0 il 1 gennaio, punti solo giocando e vincendo, chi non gioca resta a 0.
2. Ranking DUPR: ogni vittoria vale punti moltiplicati in base alla differenza tra DUPR dell'avversario e DUPR del giocatore
   (battere uno più forte vale di più). Supera la correzione delle 02:45 per questo ranking.
Domande aperte ad Andrea: i due ranking sostituiscono il metodo C o si aggiungono; i punti per vittoria (fissi o per
livello del torneo e turno); le sconfitte; il DUPR di quale data.

## Decisioni di Andrea sui ranking (5/12/2026, circa 02:55)
1. Si creano tutti e tre: Race stagionale da 0, ranking DUPR con moltiplicatore, rating di forza C.
2. Punti per vittoria: più alti nei tornei più importanti e nei turni avanzati.
3. Sconfitte: pochi punti per una sconfitta di misura contro un avversario molto più forte.
4. DUPR: quello del momento della partita (disponibilità dello storico da verificare).
Prossimo passo: documento del metodo su Drive (Google Doc) da approvare.

Documento del metodo (bozza da approvare): https://docs.google.com/document/d/1nC18aag8TY6l8BUk-UhPuyMGpb-cYo2tjmIfrnhB2to/edit
