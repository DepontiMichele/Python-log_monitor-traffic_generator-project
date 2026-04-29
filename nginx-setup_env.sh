#!/usr/bin/env bash
# =============================================================================
# nginx-setup_env.sh
# Configura l'ambiente nginx sulla VM per l'esercizio log_monitor.
#
# Effetti:
#   - installa nginx se assente, lo avvia e lo abilita
#   - aggiunge l'utente corrente al gruppo adm (accesso a access.log)
#   - inserisce location block /test-500/502/503 nel blocco server nginx
#
# Idempotente: rieseguibile senza effetti collaterali.
# Rollback: bash nginx-rollback_env.sh
#
# Prerequisiti: sudo, curl, python3.
# Eseguire: bash nginx-setup_env.sh
# =============================================================================
set -euo pipefail

OK="[OK]"; KO="[KO]"; II="[!!]"; DD="[..]"; SS="[**]"

UTENTE=$(whoami)
NGINX_DEFAULT="/etc/nginx/sites-available/default"
LOG_PATH="/var/log/nginx/access.log"

# Marker dARKs — identifica la coppia di delimitatori del blocco inserito.
# Hash SHA-256 hardcoded: identifica questo blocco specifico in questo progetto.
# Il setup cerca la presenza del marker di apertura per decidere se inserire.
# Il rollback usa la coppia apertura/chiusura per rimuovere esattamente il blocco.
MARKER="# (dARKs)::c84020c5a2966426c2fe17f02bcadab50786934e3f9cedda2752b9c979fa487b"

echo
echo "================================"
echo "   SETUP AMBIENTE NGINX"
echo "================================"
echo
echo "$SS Utente corrente: $UTENTE"
echo

# -----------------------------------------------------------------------------
# PASSO 1 — nginx: installazione e stato del servizio
# -----------------------------------------------------------------------------
echo "$DD Verifica installazione nginx..."
if command -v nginx &> /dev/null; then
    echo "$OK nginx già installato - $(nginx -v 2>&1)"
else
    echo "$II nginx non trovato. Installazione..."
    sudo apt update -qq && sudo apt install -y nginx
    echo "$OK nginx installato."
fi
echo

echo "$DD Verifica stato servizio nginx..."
if systemctl is-active --quiet nginx; then
    echo "$OK nginx attivo."
else
    sudo systemctl start nginx && sudo systemctl enable nginx
    echo "$OK nginx avviato e abilitato."
fi
echo

# Smoke test: nginx risponde su localhost prima di procedere.
echo "$DD Test HTTP su localhost..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost)
if [ "$HTTP_CODE" = "200" ]; then
    echo "$OK HTTP 200."
else
    echo "$KO Risposta inattesa: HTTP $HTTP_CODE"
    exit 1
fi
echo

# -----------------------------------------------------------------------------
# PASSO 2 — access.log: verifica esistenza e leggibilità
# -----------------------------------------------------------------------------
echo "$DD Verifica access.log..."
if [ -f "$LOG_PATH" ]; then
    echo "$OK $LOG_PATH trovato."
else
    echo "$KO $LOG_PATH non trovato. nginx ha già servito almeno una richiesta?"
    exit 1
fi
echo

# -----------------------------------------------------------------------------
# PASSO 3 — gruppo adm: necessario per leggere access.log senza sudo
# ----------------------------------------------------------------------------
echo "$DD Verifica gruppo adm per $UTENTE..."
if groups "$UTENTE" | grep -qw adm; then
    echo "$OK $UTENTE è già nel gruppo adm."
else
    sudo usermod -aG adm "$UTENTE"
    echo "$OK Aggiunto al gruppo adm."
    echo "$SS ATTENZIONE: disconnettersi e riconnettersi per rendere effettiva la modifica."
    RICHIEDE_RELOGIN=true
fi
echo

# -----------------------------------------------------------------------------
# PASSO 4 — location block 5xx: inserimento idempotente via Python inline
# -----------------------------------------------------------------------------
echo "$DD Verifica location block /test-500, /test-502, /test-503..."

# Il marker di apertura è già presente nel file → blocco già inserito, skip.
if sudo grep -qF "$MARKER" "$NGINX_DEFAULT"; then
    echo "$OK Location block già presenti — nessuna modifica."
else
    echo "$II Inserimento location block in corso..."

    # Backup preventivo: se Python o nginx -t falliscono si ripristina.
    TMPFILE=$(mktemp)
    sudo cp "$NGINX_DEFAULT" "$TMPFILE"

    sudo python3 << PYEOF
# ---------------------------------------------------------------------------
# Obiettivo: inserire il blocco location DENTRO il blocco server nginx,
# immediatamente prima della } di chiusura del server block.
#
# Strategia:
#   1. leggi il file come stringa unica
#   2. trova l'inizio del blocco server con regex (\nserver \{)
#   3. a partire da lì, trova la prima } su riga propria (\n})
#      — quella è la chiusura del server block
#   4. inserisci il testo del blocco (delimitato dai marker dARKs)
#      immediatamente prima di quella }
#
# La coppia di marker dARKs serve al rollback per identificare
# esattamente quale testo rimuovere, senza dover conoscere il contenuto.
# ---------------------------------------------------------------------------

import re

MARKER = "$MARKER"

# Il testo da inserire: marker di apertura, blocchi location, marker di chiusura.
# I marker formano una coppia — apertura e chiusura hanno lo stesso hash.
blocco = (
    "\n"
    "    " + MARKER + "\n"
    "    location /test-500 { return 500 \"Errore interno simulato\"; }\n"
    "    location /test-502 { return 502 \"Bad gateway simulato\"; }\n"
    "    location /test-503 { return 503 \"Servizio non disponibile simulato\"; }\n"
    "    " + MARKER + "\n"
)

with open("$NGINX_DEFAULT", "r") as f:
    contenuto = f.read()

# Trova il blocco server attivo (non commentato).
match_server = re.search(r'\nserver \{', contenuto)
if not match_server:
    raise ValueError("[KO] Blocco server non trovato in " + "$NGINX_DEFAULT")

# Cerca la } di chiusura del server block a partire dall'inizio del blocco.
# \n} su riga propria — non una } interna a un location block.
resto = contenuto[match_server.start():]
match_chiusura = re.search(r'\n\}', resto)
if not match_chiusura:
    raise ValueError("[KO] Chiusura blocco server non trovata.")

# Posizione assoluta della } di chiusura nel file originale.
pos_chiusura = match_server.start() + match_chiusura.start()

# Inserisce il blocco immediatamente prima della } di chiusura.
nuovo = contenuto[:pos_chiusura] + blocco + contenuto[pos_chiusura:]

with open("$NGINX_DEFAULT", "w") as f:
    f.write(nuovo)

print("[OK] Blocco inserito tra i marker dARKs.")
PYEOF

    # Verifica sintattica nginx prima di ricaricare.
    echo "$DD Verifica sintassi nginx..."
    if sudo nginx -t 2>/dev/null; then
        echo "$OK Sintassi corretta."
        sudo systemctl reload nginx
        echo "$OK nginx ricaricato."
        sleep 2
    else
        echo "$KO Errore di sintassi. Ripristino dal backup..."
        sudo cp "$TMPFILE" "$NGINX_DEFAULT"
        sudo systemctl reload nginx
        echo "$II Configurazione ripristinata."
        rm -f "$TMPFILE"
        exit 1
    fi
    rm -f "$TMPFILE"
fi
echo

# Verifica finale: i path di test devono rispondere con 5xx.
echo "$DD Verifica path di test 5xx..."
for PATH_TEST in "/test-500" "/test-502" "/test-503"; do
    CODICE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost$PATH_TEST")
    if [ "${CODICE:0:1}" = "5" ]; then
        echo "$OK http://localhost$PATH_TEST — HTTP $CODICE"
    else
        echo "$KO http://localhost$PATH_TEST — risposta inattesa: HTTP $CODICE"
    fi
done
echo

# -----------------------------------------------------------------------------
# REPORT FINALE
# -----------------------------------------------------------------------------
echo "================================"
echo "   REPORT FINALE"
echo "================================"
echo
echo "$OK nginx installato e attivo."
echo "$OK $LOG_PATH raggiungibile."
echo "$OK Path di test 5xx configurati."

if [ "${RICHIEDE_RELOGIN:-false}" = "true" ]; then
    echo
    echo "$II AZIONE RICHIESTA: disconnettersi e riconnettersi."
    echo "   Verificare dopo il relogin con: groups"
fi
echo
echo "$SS Ambiente pronto. Prossimo passo: python traffic_generator.py"
echo