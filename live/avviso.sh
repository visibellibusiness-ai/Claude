#!/bin/bash
# Mail ad Andrea dal cloud: scrive il file in pbs-pubblicazioni/posta e avvia posta.yml.
# Usa MAIL_TOKEN (token limitato a pbs-pubblicazioni) se c'è, altrimenti GH_TOKEN.
# Uso: live/avviso.sh "oggetto" "testo". Se non parte, lo dice nel log e non ferma il giro.
R=visibellibusiness-ai/pbs-pubblicazioni
[ -n "$MAIL_TOKEN" ] && export GH_TOKEN="$MAIL_TOKEN"  # vale solo dentro questo script
F="posta/live-$(date -u +%Y%m%d-%H%M%S)-$RANDOM.json"
J=$(OGGETTO="$1" TESTO="$2" python3 -c 'import html,json,os; t=os.environ["TESTO"]; print(json.dumps({"oggetto":os.environ["OGGETTO"],"testo":t,"html":"<p>"+html.escape(t).replace("\n","<br>")+"</p>"}))')
{ gh api -X PUT "repos/$R/contents/$F" -f message="posta live" -f content="$(printf '%s' "$J" | base64 | tr -d '\n')" >/dev/null \
  && gh workflow run posta.yml -R "$R" -f file="$F"; } && echo "mail richiesta: $1" || echo "::warning::mail NON partita: $1"
