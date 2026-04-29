# Monitor interattivo per log_sistema.txt — versione procedurale.
#
# Legge il file normalizzato prodotto da log_normalizer.py,
# offre un menu per filtrare per livello, contare occorrenze,
# produrre un report e salvarlo su file.
#
# Eseguire: python log_monitor.py
# Richiede: log_sistema.txt nella stessa cartella.
import os
# ---------------------------------------------------------------------------
# PATH
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "log_sistema.txt")
REPORT_PATH = os.path.join(BASE_DIR, "report.txt")

# Livelli riconosciuti — usati per validazione filtro e per il conteggio.
# I livelli ERR hanno suffisso numerico — il prefisso "ERR" viene usato
# per raggrupparli in un unico contatore "ERR (totale)".
LIVELLI_BASE = ["INFO", "WARN", "ERR"]

# ---------------------------------------------------------------------------
# leggi_log(path)
# ---------------------------------------------------------------------------
def leggi_log(path):
    """
    Legge il file di log normalizzato e restituisce una lista di dizionari.
    Solleva FileNotFoundError se il file non esiste.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(
            "[KO] File di log non trovato: " + path + "\n"
            "     Eseguire prima log_normalizer.py per generare il file."
        )

    righe = []
    saltate = 0

    with open(path, "r", encoding="utf-8") as f:
        for numero_riga, riga in enumerate(f, start=1):
            riga = riga.strip()

            # Saltiamo le righe vuote
            if not riga:
                continue

            # splittiamo con limite: "2026-04-26 15:12:20 INFO messaggio qui"
            # diventa ["2026-04-26", "15:12:20", "INFO", "messaggio qui"]
            parti = riga.split(" ", 3)
            if len(parti) < 4:
                print("[!!] Riga " + str(numero_riga) + " malformata (la riga verrà saltata): " + riga)
                saltate += 1
                continue

            # Controllo sul formato timestamp
            if "-" not in parti[0] or ":" not in parti[1]:
                print("[!!] Riga " + str(numero_riga) + " malformata (timestamp non è riconosciuto): " + riga)
                saltate += 1
                continue
            
            #aggiungiamo le parti al dizionario righe
            righe.append({
                "timestamp": parti[0] + " " + parti[1],
                "livello":   parti[2],
                "messaggio": parti[3],
            })

    if saltate > 0:
        print("[!!] Righe saltate: " + str(saltate))

    return righe

# ---------------------------------------------------------------------------
# filtra_per_livello(righe, livello)
# ---------------------------------------------------------------------------
def filtra_per_livello(righe, livello):
    """
    Filtra le righe per livello.
    "ERR" cattura ERR0, ERR2, ERR3 e qualsiasi variante ERRx.
    Restituisce una lista di dizionari.
    """
    livello = livello.strip().upper()

    risultato = []
    for riga in righe:
        if livello == "ERR":
            # ricerca tramite "ERR": catturiamo ERR0, ERR2, ERR3 … con un solo confronto
            if riga["livello"].startswith("ERR"):
                risultato.append(riga)
        else:
            #altrimenti cerchiamo il confronto esatto
            if riga["livello"] == livello:
                risultato.append(riga)

    return risultato

# ---------------------------------------------------------------------------
# conta_per_livello(righe)
# ---------------------------------------------------------------------------
def conta_per_livello(righe):
    """
    Conta le occorrenze per livello nelle righe fornite.
    Restituisce un dizionario {livello: conteggio}.
    I livelli ERRx sono contati sia singolarmente che come "ERR (totale)".
    """
    contatori = {}
    err_totale = 0

    for riga in righe:
        livello = riga["livello"]
        # dict.get(chiave, 0) evita di controllare manualmente se la chiave esiste
        contatori[livello] = contatori.get(livello, 0) + 1
        if livello.startswith("ERR"):
            err_totale += 1

    #aggiungiamo una voce per il totale degli errori
    if err_totale > 0:
        contatori["ERR (totale)"] = err_totale

    return contatori

# ---------------------------------------------------------------------------
# mostra_righe(righe, max_righe)
# ---------------------------------------------------------------------------
def mostra_righe(righe, max_righe=50):
    """
    Stampa le righe su terminale con timestamp, livello e messaggio.
    Limita l'output a max_righe righe per non saturare il terminale.
    """
    if not righe:
        print("[--] Nessuna riga trovata.")
        return

    # prendiamo i primi max_righe elementi senza modificare la lista originale
    da_mostrare = righe[:max_righe]
    omesse = len(righe) - len(da_mostrare)

    for riga in da_mostrare:
        print("  " + riga["timestamp"] + "  " + riga["livello"] + "  " + riga["messaggio"])

    if omesse > 0:
        print("[!!] ... e altre " + str(omesse) + " righe non mostrate (limite: " + str(max_righe) + ").")

# ---------------------------------------------------------------------------
# costruisci_report(righe)
# ---------------------------------------------------------------------------
def costruisci_report(righe):
    """
    Costruisce il testo del report come stringa.
    Include il conteggio per livello e le righe ERR per dettaglio.
    Restituisce la stringa completa del report.
    """
    contatori = conta_per_livello(righe)

    linee = []

    # Intestazione
    linee.append("=" * 48)
    linee.append("   REPORT LOG DI SISTEMA")
    linee.append("=" * 48)
    linee.append("")

    # Totale righe
    linee.append("Righe analizzate: " + str(len(righe)))
    linee.append("")

    # Conteggio per livello/nome — sorted() ordina in ordine alfabetico
    linee.append("--- Conteggio per livello ---")
    for livello in sorted(contatori.keys()):
        linee.append("  " + livello + ": " + str(contatori[livello]))
    linee.append("")

    # mostriamo gli errori
    linee.append("--- Dettaglio errori ---")
    righe_err = filtra_per_livello(righe, "ERR")
    if not righe_err:
        linee.append("  Nessun errore rilevato.")
    else:
        for riga in righe_err:
            linee.append("  " + riga["timestamp"] + "  " + riga["livello"] + "  " + riga["messaggio"])
    linee.append("")

    # Chiusura
    linee.append("=" * 48)

    # "\n".join() è più efficiente della concatenazione in loop con "+"
    # perché costruisce la stringa in un colpo solo
    return "\n".join(linee)

# ---------------------------------------------------------------------------
# salva_report(testo, path)
# ---------------------------------------------------------------------------
def salva_report(testo, path):
    """
    Scrive il testo del report nel file indicato.
    Sovrascrive il file se esiste.
    """
    with open(path, "w", encoding="utf-8") as f:
        f.write(testo)
        f.write("\n")   # newline finale (necessaria non solo estetica)

# ---------------------------------------------------------------------------
# mostra_menu()
# ---------------------------------------------------------------------------
def mostra_menu():
    """
    Stampa il menu principale su terminale.
    Non restituisce nulla.
    """
    print("[--] Cosa vuoi fare?")
    print()
    print("     1. Mostra tutte le righe")
    print("     2. Filtra per livello  (INFO / WARN / ERR)")
    print("     3. Conteggio per livello")
    print("     4. Report completo a terminale")
    print("     5. Salva report su file")
    print("     0. Esci")
    print()

# ---------------------------------------------------------------------------
# main()
# ---------------------------------------------------------------------------
def main():
    """
    Funzione principale — carica il log e avvia il loop del menu.
    """
    print()
    print("================================")
    print("   MONITOR DI LOG")
    print("================================")
    print()

    try:
        righe = leggi_log(LOG_PATH)
    except FileNotFoundError as e:
        print(str(e))
        return

    print("[OK] " + str(len(righe)) + " righe caricate da " + LOG_PATH)
    print()

    #menù in ciclio continuo fino a comando di uscita
    while True:
        mostra_menu()
        scelta = input("     Scelta: ").strip()
        print()

        if scelta == "0":
            print("[--] Uscita.")
            break

        elif scelta == "1":
            mostra_righe(righe)

        elif scelta == "2":
            livello_input = input("     Livello (INFO / WARN / ERR): ").strip().upper()
            # Validiamo con startswith per accettare sia "ERR" che "ERR0"
            valido = any(livello_input == b or livello_input.startswith(b) for b in LIVELLI_BASE)
            if not valido:
                print("[!!] Livello non riconosciuto: " + livello_input)
            else:
                filtrate = filtra_per_livello(righe, livello_input)
                print("[--] Righe trovate: " + str(len(filtrate)))
                print()
                mostra_righe(filtrate)

        elif scelta == "3":
            contatori = conta_per_livello(righe)
            print("[--] Conteggio per livello:")
            print()
            for livello in sorted(contatori.keys()):
                print("     " + livello + ": " + str(contatori[livello]))

        elif scelta == "4":
            report = costruisci_report(righe)
            print(report)

        elif scelta == "5":
            report = costruisci_report(righe)
            salva_report(report, REPORT_PATH)
            print("[OK] Report salvato in: " + REPORT_PATH)

        else:
            print("[!!] Scelta non riconosciuta: " + scelta)

        print()

if __name__ == "__main__":
    main()
