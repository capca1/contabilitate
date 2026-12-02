# Reguli de lucru pentru proiectul Contabilitate

## 1. Git și GitHub
- Repository: `https://github.com/capca1/contabilitate.git` (branch principal: `main`).
- După finalizarea oricărei modificări cerute de utilizator:
  1. Verifică build-ul frontend (`cd frontend; npm run build`) dacă s-au atins fișiere din `frontend/` și rulează suita de teste (`.venv\Scripts\python.exe manage.py test`).
  2. Verifică `git status` pentru a nu include niciodată secrete sau artefacte ignorate (`.env`, `db.sqlite3`, `media/`, `.venv/`, `frontend/node_modules/`, `static/dist/`, `staticfiles/`).
  3. Fă `git add`, `git commit` cu mesaj clar în română/engleză și `git push origin main` (iar dacă s-a lucrat pe un branch separat, fă merge în `main` și push pe `origin main`).

## 2. Deploy pe Synology NAS (`192.168.68.22`)
Când utilizatorul cere actualizarea aplicației pe NAS (sau „fă deploy”):
1. **Build & Push de pe PC** (Docker Desktop trebuie să fie pornit; `192.168.68.22:3000` este autentificat):
   - `docker build -t 192.168.68.22:3000/capcaunu/contabilitate:latest .`
   - `docker push 192.168.68.22:3000/capcaunu/contabilitate:latest`
2. **Actualizare pe NAS** prin `ssh 192.168.68.22` (cu `export PATH=/usr/local/bin:/bin:/usr/bin` în sesiunile non-interactive):
   - `cd /volume1/docker/contabilitate`
   - `docker compose -f compose.prod.yaml pull`
   - `docker compose -f compose.prod.yaml run --rm conta python manage.py migrate`
   - `docker compose -f compose.prod.yaml up -d`
3. **Verificare:** verifică starea containerului (`docker ps --filter name=conta`) și ultimele linii din loguri (`docker compose -f compose.prod.yaml logs --tail 25 conta`).
4. **Protecție date:** nu șterge și nu suprascrie `/volume1/docker/contabilitate/data` (SQLite + arhiva XML/ZIP e-Factura) și `.env` de pe NAS.
