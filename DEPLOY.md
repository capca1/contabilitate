# Deploy pe Synology — https://conta.gordian-eg.ro

Cloudflare (făcut): ruta `conta.gordian-eg.ro → http://conta_web:8000` pe tunelul partajat `pkptool` + aplicație Access (politica „Owner only").

## 1. O singură dată pe NAS
    mkdir -p /volume1/docker/contabilitate/data
    # în /volume1/docker/contabilitate/ pune compose.prod.yaml și un .env cu:
    #   IMAGE=192.168.68.22:3000/capcaunu/contabilitate:latest
    #   DJANGO_SECRET_KEY=<generat>
    #   DJANGO_ALLOWED_HOSTS=conta.gordian-eg.ro
    #   DJANGO_CSRF_TRUSTED_ORIGINS=https://conta.gordian-eg.ro
    #   ANAF_FERNET_KEY=<cheia Fernet — o copiezi din .env local sau generezi una nouă; NU o pierde: criptează token-urile ANAF>
    #   ANAF_REDIRECT_URI=https://conta.gordian-eg.ro/anaf/oauth/callback
    #   ANAF_EFACTURA_MEDIU=test

## 2. Build + push (pe PC)
    docker build -t 192.168.68.22:3000/capcaunu/contabilitate:latest .
    docker login 192.168.68.22:3000
    docker push 192.168.68.22:3000/capcaunu/contabilitate:latest

## 3. Pornire (pe NAS)
    docker compose -f compose.prod.yaml pull
    docker compose -f compose.prod.yaml run --rm conta python manage.py migrate
    docker compose -f compose.prod.yaml run --rm conta python manage.py createsuperuser
    docker compose -f compose.prod.yaml up -d

## Note
- SQLite pe volum (`/data`), un singur worker. Pentru volum mare se poate trece pe Postgres-ul existent.
- Backup: copiază periodic `/volume1/docker/contabilitate/data` (conține baza + XML/ZIP-urile e-Factura = arhiva legală).
- Job periodic: `docker exec <container> python manage.py anaf_sync` (programat în Task Scheduler-ul Synology).
