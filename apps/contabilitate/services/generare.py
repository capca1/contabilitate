"""Preluarea automată (idempotentă) a notelor contabile din Facturare, e-Factura, Bancă și Persoane."""
from __future__ import annotations

import calendar
import datetime as dt
from decimal import Decimal

from django.db import transaction

from apps.banca.models import Potrivire, TranzactieBancara
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Factura
from apps.persoane.models import MiscareSold, ObligatiePersoana

from ..models import NotaContabila
from .balanta import creeaza_nota, verifica_perioada_deschisa


def _deja_generata(firma, sursa_tip: str, sursa_id: int) -> bool:
    return NotaContabila.objects.filter(
        firma=firma, sursa_tip=sursa_tip, sursa_id=sursa_id
    ).exists()


@transaction.atomic
def preia_note_din_luna(firma, an: int, luna: int, user=None) -> dict:
    """Generează notele contabile lipsă dintr-o lună pe baza documentelor existente.

    Idempotent: verifică `(sursa_tip, sursa_id)` pentru a nu dubla nicio înregistrare.
    """
    luna_start = dt.date(an, luna, 1)
    luna_end = dt.date(an, luna, calendar.monthrange(an, luna)[1])
    verifica_perioada_deschisa(firma, luna_start)

    create_counts = {
        'facturi_emise': 0,
        'obligatii_persoane': 0,
        'banca_potriviri': 0,
        'banca_persoane': 0,
        'facturi_primite': 0,
    }

    # 1. Facturi emise reale (non-test)
    facturi = (
        Factura.objects.filter(
            firma=firma,
            emisa=True,
            data_emitere__range=(luna_start, luna_end),
        )
        .exclude(mediu_trimitere='test')
        .select_related('client')
        .prefetch_related('linii')
    )
    for f in facturi:
        if _deja_generata(firma, 'factura_emisa', f.pk):
            continue
        calc = f.calculeaza()
        linii = []
        if calc['fara_tva'] != 0:
            linii.append({
                'cont_debit': '4111',
                'cont_credit': '704',
                'suma': calc['fara_tva'],
                'explicatie': f'Venit factură {f.numar_complet}',
            })
        if calc['tva'] != 0:
            linii.append({
                'cont_debit': '4111',
                'cont_credit': '4427',
                'suma': calc['tva'],
                'explicatie': f'TVA colectată {f.numar_complet}',
            })
        if linii:
            creeaza_nota(
                firma=firma,
                data=f.data_emitere,
                tip='factura_emisa',
                nr_document=f.numar_complet,
                explicatie=f'Factură emisă {f.numar_complet} — {f.client.denumire}',
                linii=linii,
                sursa_tip='factura_emisa',
                sursa_id=f.pk,
                user=user,
            )
            create_counts['facturi_emise'] += 1

    # 2. Facturi primite din e-Factura (DocumentSPV)
    spv_primite = DocumentSPV.objects.filter(
        firma=firma,
        stare='parsat',
        tip__icontains='PRIMITA',
        data_emitere__range=(luna_start, luna_end),
        valoare_totala__isnull=False,
    )
    for d in spv_primite:
        if _deja_generata(firma, 'document_spv', d.pk):
            continue
        fara = d.valoare_fara_tva
        tva = d.valoare_tva or Decimal('0.00')
        tot = d.valoare_totala or Decimal('0.00')
        if fara is None:
            fara = tot - tva if firma.platitor_tva else tot
            if not firma.platitor_tva:
                tva = Decimal('0.00')
        linii = []
        if fara != 0:
            linii.append({
                'cont_debit': '628',
                'cont_credit': '401',
                'suma': fara if firma.platitor_tva else tot,
                'explicatie': f'Servicii / cheltuială {d.furnizor_nume or d.cif_emitent}',
            })
        if firma.platitor_tva and tva != 0:
            linii.append({
                'cont_debit': '4426',
                'cont_credit': '401',
                'suma': tva,
                'explicatie': f'TVA deductibilă {d.numar_factura or d.id_anaf}',
            })
        if linii:
            creeaza_nota(
                firma=firma,
                data=d.data_emitere,
                tip='document',
                nr_document=d.numar_factura or d.id_anaf,
                explicatie=f'Factură primită {d.numar_factura or d.id_anaf} — {d.furnizor_nume or d.cif_emitent}',
                linii=linii,
                sursa_tip='document_spv',
                sursa_id=d.pk,
                user=user,
            )
            create_counts['facturi_primite'] += 1

    # 3. Obligații persoane (state salarii, mandat, dividende, dobândă, decont)
    obligatii = ObligatiePersoana.objects.filter(
        firma=firma,
        data__range=(luna_start, luna_end),
    ).select_related('persoana')
    for ob in obligatii:
        if _deja_generata(firma, 'obligatie_persoana', ob.pk):
            continue
        linii = []
        for lc in (ob.linii_contabile or []):
            deb = lc.get('debit')
            cred = lc.get('credit')
            if not deb or not cred or deb == '6xx/401':
                deb = '628' if deb == '6xx/401' else deb
            linii.append({
                'cont_debit': deb,
                'cont_credit': cred,
                'suma': Decimal(str(lc.get('suma', '0'))),
                'explicatie': lc.get('explicatie', ''),
            })
        if linii:
            creeaza_nota(
                firma=firma,
                data=ob.data,
                tip='persoana',
                nr_document=ob.nr_document or f'OB-{ob.pk}',
                explicatie=f'{ob.persoana.nume} · {ob.get_tip_display()}' + (f' ({ob.luna_referinta})' if ob.luna_referinta else ''),
                linii=linii,
                sursa_tip='obligatie_persoana',
                sursa_id=ob.pk,
                user=user,
            )
            create_counts['obligatii_persoane'] += 1

    # 4. Tranzacții bancare potrivite cu documente
    tranzactii = TranzactieBancara.objects.filter(firma=firma).in_luna_contabila(luna_start).select_related('cont')
    for t in tranzactii:
        cont_banca = '5121' if (t.moneda or t.cont.moneda) == 'RON' else '5124'
        data_tr = t.data_contabila

        if t.stare in ('potrivita', 'partiala'):
            if _deja_generata(firma, 'tranzactie_banca', t.pk):
                continue
            potriviri = list(
                Potrivire.objects.filter(tranzactie=t, confirmata=True)
                .select_related('factura', 'document_spv', 'document_contabil')
            )
            linii = []
            for pot in potriviri:
                suma = pot.suma or abs(t.suma)
                if suma <= 0:
                    continue
                if pot.factura_id:
                    linii.append({
                        'cont_debit': cont_banca if t.suma > 0 else '4111',
                        'cont_credit': '4111' if t.suma > 0 else cont_banca,
                        'suma': suma,
                        'explicatie': pot.eticheta,
                    })
                else:
                    linii.append({
                        'cont_debit': '401' if t.suma < 0 else cont_banca,
                        'cont_credit': cont_banca if t.suma < 0 else '401',
                        'suma': suma,
                        'explicatie': pot.eticheta,
                    })
            if linii:
                creeaza_nota(
                    firma=firma,
                    data=data_tr,
                    tip='banca',
                    nr_document=t.referinta[:80] or f'TR-{t.pk}',
                    explicatie=f'Bancă {t.cont.iban_scurt}: {t.contrapartida or t.descriere}'[:255],
                    linii=linii,
                    sursa_tip='tranzactie_banca',
                    sursa_id=t.pk,
                    user=user,
                )
                create_counts['banca_potriviri'] += 1

        elif t.stare == 'asociat':
            if _deja_generata(firma, 'tranzactie_banca_pers', t.pk):
                continue
            miscari = list(MiscareSold.objects.filter(tranzactie=t).select_related('persoana'))
            linii = []
            for m in miscari:
                cont_p = m.cont_contabil
                if cont_p == '461/462':
                    cont_p = '461' if m.suma > 0 else '462'
                abs_s = abs(m.suma)
                if abs_s <= 0:
                    continue
                if m.suma < 0:
                    # Plată din bancă către persoană
                    linii.append({
                        'cont_debit': cont_p,
                        'cont_credit': cont_banca,
                        'suma': abs_s,
                        'explicatie': f'{m.persoana.nume} — {m.get_categorie_display()}',
                    })
                else:
                    # Încasare în bancă de la persoană
                    linii.append({
                        'cont_debit': cont_banca,
                        'cont_credit': cont_p,
                        'suma': abs_s,
                        'explicatie': f'{m.persoana.nume} — {m.get_categorie_display()}',
                    })
            if linii:
                creeaza_nota(
                    firma=firma,
                    data=data_tr,
                    tip='banca',
                    nr_document=t.referinta[:80] or f'TR-{t.pk}',
                    explicatie=f'Decontare persoană ({t.cont.iban_scurt}): {t.contrapartida or t.descriere}'[:255],
                    linii=linii,
                    sursa_tip='tranzactie_banca_pers',
                    sursa_id=t.pk,
                    user=user,
                )
                create_counts['banca_persoane'] += 1

    create_counts['total'] = sum(create_counts.values())
    return create_counts
