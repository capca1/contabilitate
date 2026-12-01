# Contabilitate — facturare + e-Factura ANAF

Django multifirmă. Faza 1: clienți (preluare ANAF/VIES), facturi emise, trimitere la e-Factura (UBL CIUS-RO), urmărire stare, arhivare răspuns semnat MF.

## Pornire
    python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
    copy .env.example .env      # completează ANAF_FERNET_KEY, ANAF_REDIRECT_URI
    .venv\Scripts\python manage.py migrate
    .venv\Scripts\python manage.py createsuperuser
    .venv\Scripts\python manage.py runserver

## Configurare (Admin)
1. **Firmă** (+ acces utilizatori) și **Serie factură** (bifează „implicită").
2. **Aplicație OAuth ANAF**: client_id/secret din portalul ANAF (redirect_uri https identic cu cel înregistrat; mediu test/prod).
3. Meniu **Conectare ANAF** → „Autorizează cu certificat" (browserul cere certificatul calificat; o dată pe an).

## Operare
Client nou → „Preia din ANAF/VIES" · Factură nouă → Emite (alocă numărul) → Trimite la ANAF → Verifică starea.
Job periodic (Task Scheduler): `python manage.py anaf_sync` (refresh token + stare facturi în prelucrare).
