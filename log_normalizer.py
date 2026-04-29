# Legge il log grezzo di nginx (Combined Log Format) e produce
# log_sistema.txt nel formato normalizzato del corso.
#
# Formato input (nginx Combined Log Format):
#   IP - - [timestamp] "METHOD path PROTO" codice bytes "-" "agent"
#
# Formato output:
#   YYYY-MM-DD HH:MM:SS INFO messaggio
#   YYYY-MM-DD HH:MM:SS WARN messaggio
#   YYYY-MM-DD HH:MM:SS ERR0 messaggio
#
# Eseguire: python log_normalizer.py
# Richiede: accesso in lettura a /var/log/nginx/access.log (gruppo adm)

import os

# ---------------------------------------------------------------------------
# PATH
# ---------------------------------------------------------------------------

NGINX_LOG = "/var/log/nginx/access.log"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_PATH = os.path.join(BASE_DIR, "log_sistema.txt")

# ---------------------------------------------------------------------------
# Dizionario per la conversione del mese testuale in numero.
# Usato da converti_timestamp().
# Il formato nginx usa mesi in inglese abbreviati: Jan, Feb, Mar, ...
# ---------------------------------------------------------------------------

MESI = {
    "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
    "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
    "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"
}

def converti_timestamp(ts_nginx):
    """
    Converte il timestamp nginx in formato YYYY-MM-DD HH:MM:SS.
    ts_nginx e' la stringa tra [ ] nel log, es: 26/Apr/2026:15:12:20 +0000
    Restituisce la stringa convertita oppure ts_nginx invariato se il parsing fallisce.
    """
    try:
        data_ora = ts_nginx.split(" ")[0]
        parti = data_ora.split(":")
        data = parti[0]
        ora = parti[1]
        minuti = parti[2]
        secondi = parti[3]

        giorno, mese_testo, anno = data.split("/")
        mese = MESI.get(mese_testo, "00")

        return anno + "-" + mese + "-" + giorno + " " + ora + ":" + minuti + ":" + secondi

    except (IndexError, ValueError):
        return ts_nginx

def normalizza_livello(codice_http):
    """
    Converte il codice HTTP intero nel livello normalizzato.
    Restituisce una stringa: "INFO", "WARN", o "ERRx".

    Mapping:
        2xx e 3xx  →  INFO
        4xx        →  WARN
        5xx        →  ERRx  (x e' la cifra delle unita' del codice)
    """
    if 200 <= codice_http <= 399:
        return "INFO"
    elif 400 <= codice_http <= 499:
        return "WARN"
    elif 500 <= codice_http <= 599:
        return "ERR" + str(codice_http % 10)
    else:
        return "INFO"

def parsa_riga(riga):
    """
    Parsa una riga nginx Combined Log Format.
    Restituisce (timestamp_nginx, codice_http, path) oppure None.
    codice_http e' un intero.

    Strategia di parsing con split('"'):
        parti[0]  contiene "IP - - [timestamp] "
        parti[1]  contiene "GET /path HTTP/1.1"
        parti[2]  contiene " codice bytes "
    """
    riga = riga.strip()
    if not riga:
        return None
    try:
        parti = riga.split('"')
        
        richiesta = parti[1]
        path = richiesta.split(" ")[1]

        codice_http = int(parti[2].strip().split(" ")[0])

        inizio = parti[0].index("[") + 1
        fine = parti[0].index("]")

        timestamp_nginx = parti[0][inizio:fine]

        return (timestamp_nginx, codice_http, path)

    except (IndexError, ValueError):
        print("[!!] Riga non parsabile")
        return None

def costruisci_messaggio(codice_http, path):
    """
    Costruisce il messaggio human-readable per la riga normalizzata.
    Restituisce una stringa descrittiva del codice e del path.
    """
    if 200 <= codice_http <= 299:
        return "Richiesta completata con successo: " + path
    elif 300 <= codice_http <= 399:
        return "Redirect: " + path
    elif codice_http == 404:
        return "Risorsa non trovata: " + path
    elif 400 <= codice_http <= 499:
        return "Errore client HTTP " + str(codice_http)
    elif codice_http == 500:
        return "Errore interno al server: " + path
    elif codice_http == 502:
        return "Bad gateway - risposta incoerente dall'upstream: " + path
    elif codice_http == 503:
        return "Servizio non disponibile: " + path
    else:
        return "HTTP " + str(codice_http) + ": " + path

def normalizza_log(input_path, output_path):
    """
    Legge input_path (nginx access.log) e scrive output_path (formato normalizzato).
    Restituisce una tupla (righe_convertite, righe_saltate).
    Solleva FileNotFoundError se il log non esiste.
    Solleva PermissionError se l'utente non ha accesso in lettura.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(
            "[KO] Log nginx non trovato: " + input_path + "\n"
            "     nginx e' attivo? Verificare con: systemctl status nginx"
        )

    righe_convertite = 0
    righe_saltate = 0

    with open(input_path, "r", encoding="utf-8") as f_in, \
        open(output_path, "w", encoding="utf-8") as f_out:

        for riga in f_in:
            risultato = parsa_riga(riga)
            if risultato is None:
                righe_saltate += 1
                continue
            
            timestamp_nginx, codice_http, path = risultato
            timestamp = converti_timestamp(timestamp_nginx)
            livello = normalizza_livello(codice_http)
            messaggio = costruisci_messaggio(codice_http, path)

            riga_normalizzata = timestamp + " " + livello + " " + messaggio
            f_out.write(riga_normalizzata + "\n")
            righe_convertite += 1

    return righe_convertite, righe_saltate

def main():
    """
    Funzione principale — normalizza il log nginx e produce log_sistema.txt.
    """
    print()
    print("================================")
    print("   NORMALIZZATORE LOG NGINX")
    print("================================")
    print()
    print("[**] Input : " + NGINX_LOG)
    print("[**] Output: " + OUTPUT_PATH)
    print()

    try:
        print("[..] Normalizzazione in corso...")
        convertite, saltate = normalizza_log(NGINX_LOG, OUTPUT_PATH)
        print("[OK] Completato.")
        print()
        print("[--] Righe convertite : " + str(convertite))
        if saltate > 0:
            print("[!!] Righe saltate    : " + str(saltate))
        print()
        print("[**] File prodotto: " + OUTPUT_PATH)

    except FileNotFoundError as e:
        print(str(e))
    except PermissionError:
        print("[KO] Permesso negato: " + NGINX_LOG)
        print("     Verificare di essere nel gruppo adm.")
        print("     Comando: groups")
        print("     Se adm non compare: bash setup_env.sh + re-login.")

if __name__ == "__main__":
    main()