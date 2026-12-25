"""Bot local de démonstration, en lecture seule; utilisation réservée aux IDs autorisés."""
import os
import time
import requests
from dotenv import load_dotenv

def main():
    load_dotenv()
    token=os.getenv("TELEGRAM_BOT_TOKEN")
    key=os.getenv("API_KEY_TECHNICIEN")
    ids={x.strip() for x in os.getenv("TELEGRAM_ALLOWED_USER_IDS","").split(",") if x.strip()}
    if not token or not key or not ids:
        raise SystemExit("Configurer TELEGRAM_BOT_TOKEN et TELEGRAM_ALLOWED_USER_IDS dans .env.")
    base=f"https://api.telegram.org/bot{token}"
    api=os.getenv("MAINTIDOC_API_URL","http://127.0.0.1:8000")
    offset=None
    while True:
        try:
            r=requests.get(base+"/getUpdates",params={"timeout":25,"offset":offset,"allowed_updates":'["message"]'},timeout=35)
            r.raise_for_status()
            for update in r.json().get("result",[]):
                offset=update["update_id"]+1
                msg=update.get("message",{})
                if str(msg.get("from",{}).get("id")) not in ids or msg.get("chat",{}).get("type")!="private":
                    continue
                q=msg.get("text","").strip()
                if q=="/start":
                    answer="MAINTiDOC — Posez une question documentaire. Ne transmettez pas de données sensibles."
                elif q.startswith("/") or not 3<=len(q)<=1000:
                    answer="Posez une question de maintenance (3 à 1000 caractères)."
                else:
                    response=requests.post(api+"/ask",headers={"x-api-key":key},json={"question":q},timeout=300)
                    if response.ok:
                        obj=response.json()
                        sources="\n".join(f"[{c['ref']}] {c['title']} p. {c['page']}" for c in obj["citations"])
                        answer=obj["answer"]+"\n"+sources
                    else:
                        answer="Service indisponible ou accès refusé."
                for i in range(0,len(answer),3500):
                    requests.post(base+"/sendMessage",json={"chat_id":msg["chat"]["id"],"text":answer[i:i+3500]},timeout=20).raise_for_status()
        except requests.RequestException:
            print("Communication indisponible; nouvelle tentative dans 10 s.")
            time.sleep(10)
if __name__=="__main__":main()
