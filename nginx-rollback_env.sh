#!/usr/bin/env bash
# =============================================================================
# nginx-rollback_env.sh
# Ripristina l'ambiente nginx allo stato precedente al setup.
#
# Effetti:
#   - rimuove il blocco location delimitato dai marker dARKs
#   - rimuove l'utente corrente dal gruppo adm
#   - arresta e disabilita nginx (default) o lo rimuove (--remove-nginx)
#
# Idempotente: rieseguibile senza effetti collaterali.
# Prerequisiti: sudo, curl, python3.
# Eseguire: bash nginx-rollback_env.sh [--remove-nginx]
# =============================================================================
set -euo pipefail

OK="[OK]"; KO="[KO]"; II="[!!]"; DD="[..]"; SS="[**]"

UTENTE=$(whoami)
NGINX_DEFAULT="/etc/nginx/sites-available/default"

# Stesso marker del setup — hash identico per entrambe le operazioni.
# La coppia apertura/chiusura nel file è identificata da questo hash.
# Il rollback cerca le due occorrenze e taglia tutto ciò che sta tra loro,
# marker inclusi — lascia il file esattamente com'era prima del setup.
MARKER="# (dARKs)::c84020c5a2966426c2fe17f02bcadab50786934e3f9cedda2752b9c979fa487b"

# Flag --remove-nginx: rimuove nginx dal sistema invece di arrestarlo.
REMOVE_NGINX=false
if [ "${1:-}" = "--remove-nginx" ]; then
    REMOVE_NGINX=true
fi

echo
echo "================================"
echo "   ROLLBACK AMBIENTE NGINX"
echo "================================"
echo
echo "$SS Utente corrente: $UTENTE"
[ "$REMOVE_NGINX" = "true" ] && echo "$II Modalità: rimozione completa nginx attiva."
echo

# -----------------------------------------------------------------------------
# PASSO 1 — location block 5xx: rimozione tramite coppia marker dARKs
# -----------------------------------------------------------------------------
echo "$DD Verifica location block nei marker dARKs..."

# Il marker non è presente nel file → blocco già rimosso, skip.
if ! sudo grep -qF "$MARKER" "$NGINX_DEFAULT"; then
    echo "$OK Location block non presenti — nessuna modifica necessaria."
else
    echo "$II Rimozione blocco tra i marker dARKs..."

    # Backup preventivo prima di modificare il file.
    TMPFILE=$(mktemp)
    sudo cp "$NGINX_DEFAULT" "$TMPFILE"

    sudo python3 << PYEOF
# ---------------------------------------------------------------------------
# Obiettivo: rimuovere esattamente il testo inserito dal setup,
# identificato dalla coppia di marker dARKs (apertura e chiusura).
#
# Strategia:
#   1. leggi il file come stringa unica
#   2. trova la posizione della prima occorrenza del marker (apertura)
#      — risaliamo all'inizio della riga per includere l'indentazione
#   3. trova la posizione della seconda occorrenza del marker (chiusura)
#      — avanziamo fino alla fine della riga per includere il newline
#   4. taglia tutto ciò che sta tra le due posizioni, marker inclusi
#
# Il risultato è il file originale senza tracce del blocco inserito.
# ---------------------------------------------------------------------------

MARKER = "$MARKER"

with open("$NGINX_DEFAULT", "r") as f:
    contenuto = f.read()

# Prima occorrenza del marker — inizio del blocco da rimuovere.
inizio = contenuto.find(MARKER)
if inizio == -1:
    raise ValueError("[KO] Marker di apertura non trovato.")

# Risali all'inizio della riga (inclusa l'indentazione prima del marker).
# Cerchiamo il newline che precede il marker per includere gli spazi iniziali.
inizio_riga = contenuto.rfind("\n", 0, inizio)
# inizio_riga punta al \n prima della riga — lo includiamo nel taglio.

# Seconda occorrenza del marker — fine del blocco da rimuovere.
fine = contenuto.find(MARKER, inizio + len(MARKER))
if fine == -1:
    raise ValueError("[KO] Marker di chiusura non trovato.")

# Avanza fino alla fine della riga del marker di chiusura (incluso \n).
fine_riga = contenuto.find("\n", fine)
if fine_riga == -1:
    fine_riga = len(contenuto)  # marker di chiusura è l'ultima riga del file

# Taglia: tutto prima di inizio_riga + tutto dopo fine_riga.
# inizio_riga è il \n che precede il blocco — lo conserviamo.
nuovo = contenuto[:inizio_riga] + contenuto[fine_riga:]

with open("$NGINX_DEFAULT", "w") as f:
    f.write(nuovo)

print("[OK] Blocco dARKs rimosso.")
PYEOF

    echo "$DD Verifica sintassi nginx..."
    if sudo nginx -t 2>/dev/null; then
        echo "$OK Sintassi corretta."
        sudo systemctl reload nginx
        echo "$OK nginx ricaricato."
        sleep 1
    else
        echo "$KO Errore di sintassi. Ripristino dal backup..."
        sudo cp "$TMPFILE" "$NGINX_DEFAULT"
        sudo systemctl reload nginx
        echo "$II Configurazione ripristinata dal backup."
        rm -f "$TMPFILE"
        exit 1
    fi

    rm -f "$TMPFILE"
fi
echo

# Verifica: i path rimossi devono tornare 404.
echo "$DD Verifica rimozione path di test..."
if systemctl is-active --quiet nginx; then
    for PATH_TEST in "/test-500" "/test-502" "/test-503"; do
        CODICE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost$PATH_TEST")
        if [ "$CODICE" = "404" ]; then
            echo "$OK http://localhost$PATH_TEST — HTTP $CODICE (rimosso correttamente)"
        else
            echo "$II http://localhost$PATH_TEST — HTTP $CODICE (verifica manuale consigliata)"
        fi
    done
else
    echo "$DD nginx non attivo — verifica path saltata."
fi
echo

# -----------------------------------------------------------------------------
# PASSO 2 — gruppo adm: rimozione
# -----------------------------------------------------------------------------
echo "$DD Verifica gruppo adm per $UTENTE..."
if groups "$UTENTE" | grep -qw adm; then
    sudo gpasswd -d "$UTENTE" adm
    echo "$OK Rimosso dal gruppo adm."
    echo "$SS ATTENZIONE: disconnettersi e riconnettersi per rendere effettiva la modifica."
    RICHIEDE_RELOGIN=true
else
    echo "$OK $UTENTE non è nel gruppo adm — nessuna modifica necessaria."
fi
echo

# -----------------------------------------------------------------------------
# PASSO 3 — nginx: arresto o rimozione completa
# -----------------------------------------------------------------------------
if [ "$REMOVE_NGINX" = "true" ]; then
    echo "$DD Arresto e rimozione completa nginx..."
    sudo systemctl stop nginx
    sudo systemctl disable nginx
    sudo apt remove -y nginx nginx-common && sudo apt autoremove -y
    echo "$OK nginx rimosso dal sistema."
else
    echo "$DD Arresto e disabilitazione nginx..."
    sudo systemctl stop nginx
    sudo systemctl disable nginx
    echo "$OK nginx arrestato e disabilitato (pacchetto conservato)."
    echo "$DD Per rimuovere completamente: bash nginx-rollback_env.sh --remove-nginx"
fi
echo

# -----------------------------------------------------------------------------
# REPORT FINALE
# -----------------------------------------------------------------------------
echo "================================"
echo "   REPORT FINALE"
echo "================================"
echo
echo "$OK Location block dARKs rimossi."
echo "$OK $UTENTE rimosso dal gruppo adm."
[ "$REMOVE_NGINX" = "true" ] \
    && echo "$OK nginx rimosso dal sistema." \
    || echo "$OK nginx arrestato e disabilitato."

if [ "${RICHIEDE_RELOGIN:-false}" = "true" ]; then
    echo
    echo "$II AZIONE RICHIESTA: disconnettersi e riconnettersi."
    echo "   Verificare dopo il relogin con: groups"
fi
echo
echo "$SS Ambiente ripristinato."
echo