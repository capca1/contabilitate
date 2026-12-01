# Modul „Extrase bancare" — plan de lucru și funcții minimale

## Obiectiv
Extrasele bancare (Revolut Business, ING Business; fișiere editabile CSV/XLSX) se încarcă, se unifică într-un singur
registru de tranzacții (cu vedere separată pe bancă și IBAN), se potrivesc cu documentele plătite sau încasate și
alimentează inventarul documentelor lipsă din „Dosar contabil".

## Model de date (app `banca`)
| Tabel | Rol |
|---|---|
| `ContBancar` | un IBAN al unei firme: bancă, monedă, denumire, profilul de import salvat (maparea coloanelor) |
| `ImportExtras` | un fișier încărcat: original păstrat, hash (nu se încarcă de două ori), perioadă, rânduri noi/duplicate |
| `TranzactieBancara` | registrul unificat: dată, sumă cu semn, monedă, descriere, contraparte, IBAN contraparte, referință, sold, rând brut (JSON), cheie de deduplicare |
| `Potrivire` | legătura tranzacție ↔ document (factură primită din ANAF, factură emisă, document încărcat), cu scor și motiv |

## Funcții minimale (MVP) — faza 1 (implementată)
1. Conturi bancare: adăugare/editare, pe bancă și IBAN.
2. Import CSV și XLSX: detectare automată a antetului, a separatorului și a codării; propunere automată de mapare a
   coloanelor (română + engleză); ecran de mapare cu previzualizare; profil salvat pe cont (la următorul import nu se mai mapează).
3. Sume: format RO/EN (`1.234,56` / `1,234.56`), coloană unică cu semn sau coloane Debit/Credit separate.
4. Deduplicare: același fișier nu se încarcă de două ori; rândurile suprapuse între extrase se ignoră.
5. Registru unificat cu filtre: bancă, IBAN, lună, încasări/plăți, stare de potrivire, căutare; totaluri pe filtru.
6. Istoric importuri, cu rezultat (noi / duplicate / sărite).
7. Potrivire cu documente (propuneri, nu confirmări automate):
   - plăți → facturi primite din ANAF (IBAN furnizor, număr factură în descriere, sumă exactă, nume furnizor, CUI);
   - încasări → facturi emise (număr factură, sumă, client);
   - la confirmare, documentul se marchează plătit/încasat cu data tranzacției.
8. „Fără document" (justificare) și „Ignoră" (transfer intern, comision) pe tranzacție.
9. Inventar documente lipsă: plățile fără document intră în „Dosar contabil" ca lipsă.

## Faza 1b — parsere pe mostrele reale (implementat)
Verificat pe 4 extrase reale (2 × Revolut Business, 2 × ING Business): 65 / 59 / 27 / 27 tranzacții, soldurile finale coincid.
- **Revolut:** contul se ia din coloana `International account number` (un fișier = un cont, creat automat), contrapartea din
  `Beneficiary name` sau `Sender name`, IBAN-ul din `Beneficiary IBAN` sau `Sender account`, factura din `Reference`; stările
  `DECLINED/FAILED/REVERTED/PENDING` se sar; `ID` este cheia de deduplicare; datele sunt fără oră.
- **ING:** separator `;`, sume cu virgulă, rândurile „Initial/End balance" se sar, contul pe fiecare rând (`account number`),
  `CUI Counterparty`, referințe extrase din detalii (`Bank reference`, `Instant reference`, `Internal reference`) pentru deduplicare.
- **Clasificare automată:** comisioane și dobânzi bancare și transferurile între conturile proprii ale firmei nu cer document;
  reguli proprii (ex. „Trezoreria" sau avansuri către asociat) din pagina „Reguli".
- **Potrivire îmbunătățită:** CUI-ul contrapartidei, număr de factură fără serie („FACTURA 0622"), facturi emise din ANAF
  (nu doar din aplicație), mențiunea „sumă diferită" când numărul se potrivește dar suma nu.
- Ordinea cronologică din fișier se reține (Revolut exportă cele mai noi rânduri primele), pentru soldul curent corect.

## Faza 2a — alocarea pe sume (implementat)
- O tranzacție se poate aloca pe mai multe documente (selecție multiplă, cu suma editabilă pe fiecare) și un document poate fi
  plătit/încasat în mai multe tranșe. Un document devine „plătit/încasat" doar când alocările îl acoperă integral (toleranță 0,01);
  până atunci apare „plătit parțial X din Y". O tranzacție e „potrivită" când e alocată integral și „parțial alocată" când mai are rest.
- Combinații exacte propuse automat: documente ale aceluiași partener (IBAN/CUI/nume) ale căror restanțe însumează exact tranzacția
  (ex. 4.500 = 4.000 + 500); propunerea se confirmă dintr-un click, inclusiv în blocul „Caută și confirmă cele sigure".
- Restul nealocat al unei tranzacții intră în lipsurile „Dosarului contabil" cu valoarea rămasă; poate fi justificat.
- Desfacere pe alocare sau pe toată tranzacția; documentele revin (parțial) neplătite.

## Faza 2 (rămas)
- Cursuri valutare pentru conturi în EUR/USD.
- Reguli de potrivire învățate (furnizor → categorie, abonamente recurente).
- Transferuri între conturile proprii (Revolut ↔ ING) recunoscute automat și excluse din lipsuri.

## Faza 3 — funcții tipice, la cerere
- Categorii de cheltuieli și export pentru contabil (CSV pe cont/lună, registru de bancă).
- Sold calculat vs. sold din extras (control de integritate), alertă pe goluri între extrase.
- Prognoză de plăți din scadențele facturilor primite.
- Import automat prin API Revolut Business (în locul fișierelor), dacă se dorește.

## Cum se lucrează pe mostre
Se trimit 1–2 fișiere reale pe bancă (se pot anonimiza numele și sumele; contează structura coloanelor și formatul datelor și
sumelor). Pe ele se scrie parserul dedicat și testele; până atunci importul generic cu mapare funcționează pe orice CSV/XLSX.
