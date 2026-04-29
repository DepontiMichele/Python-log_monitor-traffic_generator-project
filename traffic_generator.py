# Genera traffico HTTP simulato su nginx per popolare access.log.
#
# Eseguire: python traffic_generator.py
# Richiede: nginx attivo su localhost, libreria requests nel venv.
# Installare requests se assente: pip install requests

import requests
import time
import random
import os
import subprocess

# ---------------------------------------------------------------------------
# PARAMETRI — modificare qui prima di eseguire.
#
# Limiti consigliati per ambiente locale:
#   N_RICHIESTE_*  non superare 50 per categoria.
#   DELAY_MIN      non scendere sotto 0.05 secondi.
#   DELAY_MAX      non superare 2.0 secondi.
# ---------------------------------------------------------------------------

BASE_URL = "http://localhost"

N_RICHIESTE_OK   = 20
N_RICHIESTE_WARN = 10
N_RICHIESTE_ERR  =  5

DELAY_MIN = 0.1
DELAY_MAX = 0.4

NGINX_LOG = "/var/log/nginx/access.log"

# ---------------------------------------------------------------------------
# PATH — liste di URL da richiedere per categoria.
# ---------------------------------------------------------------------------

PATH_OK = [
    "/",
    "/index.html",
    "/index.nginx-debian.html",
]
PATH_WARN = [
    "/admin",
    "/config.php",
    "/login",
    "/api/v1/users",
    "/.env",
    "/wp-admin",
    "/phpmyadmin",
    "/backup",
]
PATH_ERR = [
    "/test-500",
    "/test-502",
    "/test-503",
]

def controlla_log_esistente(path):
    """
    Controlla se il file di log nginx esiste e contiene righe.
    Se il file e' non vuoto chiede all'utente se conservare o cancellare
    il contenuto esistente prima di generare nuovo traffico.
    Restituisce True se si puo' procedere, False se l'utente vuole uscire.
    """
    if not os.path.exists(path):
        return True

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            righe = sum(1 for _ in f)
    except PermissionError:
        print("[!!] Impossibile leggere " + path + " — permesso negato.")
        print("     Verificare di essere nel gruppo adm.")
        return False

    if righe == 0:
        return True

    print("[!!] Il file di log esistente contiene " + str(righe) + " righe:")
    print("     " + path)
    print()
    print("     Cosa vuoi fare?")
    print("     1. Conserva il log esistente e aggiungi nuovo traffico")
    print("     2. Cancella il log esistente e riparte da zero")
    print("     0. Esci senza generare traffico")
    print()

    while True:
        scelta = input("     Scelta: ").strip()

        if scelta == "0":
            print()
            print("[--] Uscita senza modifiche.")
            return False

        elif scelta == "1":
            print()
            print("[OK] Log conservato — il nuovo traffico verra' aggiunto in coda.")
            return True

        elif scelta == "2":
            try:
                with open(path, "w", encoding="utf-8") as f:
                    pass
                print()
                print("[OK] Log azzerato.")
                return True
            except PermissionError:
                try:
                    subprocess.run(
                        ["sudo", "truncate", "-s", "0", path],
                        check=True
                    )
                    print()
                    print("[OK] Log azzerato.")
                    return True
                except subprocess.CalledProcessError:
                    print()
                    print("[KO] Impossibile azzerare il log anche con sudo.")
                    print("     Verificare la configurazione sudoers.")
                    print("     Comando manuale: sudo truncate -s 0 " + path)
                    return False

        else:
            print("     Scelta non riconosciuta. Inserire 0, 1 o 2.")

def invia_richiesta(url):
    """
    Invia una richiesta GET all'URL indicato.
    Restituisce il codice HTTP come intero oppure None se la connessione fallisce.
    """
    try:
        res = requests.get(url, timeout=5)
        return res.status_code
    except requests.exceptions.ConnectionError:
        print()
        print("[KO] Connessione rifiutata su: " + url)
        print("     nginx e' attivo? Verifica con 'systemctl status nginx'!")
        print()
        return None
    except requests.exceptions.ConnectTimeout:
        print("[KO] Timeout scaduto: " + url)
        print()
        return None

def genera_traffico(path_list, n_richieste, etichetta):
    """
    Invia n_richieste richieste GET su path scelti casualmente da path_list.
    Stampa l'avanzamento e restituisce il dizionario dei codici ricevuti.
    """
    contatori = {}
    print("[..] " + etichetta + " — " + str(n_richieste) + " richieste...")

    for i in range(n_richieste):
        path = random.choice(path_list)
        url = BASE_URL + path
        codice = invia_richiesta(url)

        if codice is not None:
            contatori[codice] = contatori.get(codice, 0) + 1

        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    return contatori

def stampa_report(risultati):
    """
    Stampa il riepilogo dei codici HTTP ricevuti.
    Non restituisce nulla.
    """
    print()
    print("[--] Resoconto delle richieste inviate per status_code: ")
    print()

    tot = sum(risultati.values())

    for codice in sorted(risultati.keys()):
        conteggio = risultati[codice]
        print("     HTTP " + str(codice) + " : " + str(conteggio) + " richieste.")

    print("     Totale: " + str(tot) + " richieste.")
    print("[**] Log generato in: /var/log/nginx/access.log")
    print("[**] Utilizzare log_normalizer.py per convertire il log.")

def main():
    """
    Funzione principale — genera traffico nelle tre categorie in sequenza.
    Aggrega i contatori e produce il report finale.
    """
    print()
    print("================================")
    print("   GENERATORE DI TRAFFICO")
    print("================================")
    print()
    print("[**] BASE_URL    : " + BASE_URL)
    print("[**] Richieste OK  : " + str(N_RICHIESTE_OK))
    print("[**] Richieste WARN: " + str(N_RICHIESTE_WARN))
    print("[**] Richieste ERR : " + str(N_RICHIESTE_ERR) + " per path")
    print("[**] Delay         : " + str(DELAY_MIN) + " - " + str(DELAY_MAX) + " sec")
    print()

    if not controlla_log_esistente(NGINX_LOG):
        return

    risultati_totali = {}

    # RICHIESTE NORMALI > PATH VALIDO
    r = genera_traffico(PATH_OK, N_RICHIESTE_OK, "Richieste OK")
    for codice, n in r.items():
        risultati_totali[codice] = risultati_totali.get(codice, 0) + n
    print()
    # RICHIESTE PATH INESISTENTE > 404
    r = genera_traffico(PATH_WARN, N_RICHIESTE_WARN, "Richieste WARN")
    for codice, n in r.items():
        risultati_totali[codice] = risultati_totali.get(codice, 0) + n
    print()
    # RICHIESTE PATH DI TEST 5XX > CONNESSIONI RESPINTE
    r = genera_traffico(PATH_ERR, N_RICHIESTE_ERR, "Richieste ERR")
    for codice, n in r.items():
        risultati_totali[codice] = risultati_totali.get(codice, 0) + n
    print()

    stampa_report(risultati_totali)

if __name__ == "__main__":
    main()