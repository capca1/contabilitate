"""SPVWS2 (mTLS prin Agent local Windows): coadă cereri, arhivă fișe ROL/mesaje și API agent."""
from __future__ import annotations

import datetime as dt
import functools
import io
import json
import mimetypes
import zipfile

from django.contrib import messages
from django.core.files.base import ContentFile
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.dosar.models import DocumentContabil
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import payload_dict
from apps.firme.models import firme_pentru, normalize_cif

from .models import CerereSPVFiscal, MesajSPVFiscal, TokenAgentSPV


def _parse_spv_date(raw: str):
    txt = (raw or '').strip()
    if not txt:
        return None
    for fmt in ('%d.%m.%Y %H:%M:%S', '%Y%m%d%H%M%S', '%Y%m%d%H%M', '%Y-%m-%d %H:%M:%S', '%d.%m.%Y'):
        try:
            naive = dt.datetime.strptime(txt[:19], fmt)
            return timezone.make_aware(naive, timezone.get_current_timezone())
        except ValueError:
            continue
    return None


def _agent_auth(view_func):
    """Autentificare prin Bearer TokenAgentSPV fără CSRF pentru agentul de pe PC."""
    @csrf_exempt
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        auth = request.META.get('HTTP_AUTHORIZATION', '')
        raw_token = ''
        if auth.startswith('Bearer '):
            raw_token = auth[7:].strip()
        elif request.GET.get('token'):
            raw_token = request.GET['token'].strip()
        if not raw_token:
            return JsonResponse({'error': 'Token agent lipsă.'}, status=401)
        tok = TokenAgentSPV.objects.filter(token=raw_token, activ=True).select_related('user').first()
        if not tok:
            return JsonResponse({'error': 'Token agent invalid sau revocat.'}, status=401)
        tok.ultima_activitate = timezone.now()
        tok.save(update_fields=['ultima_activitate'])
        request.agent_token = tok
        request.user = tok.user
        return view_func(request, *args, **kwargs)
    return wrapper


def _build_ps1_script(server_url: str, token: str) -> str:
    # Template PowerShell compatibil PS 5.1 & PS 7 pe Windows 10/11 (zero dependențe externe).
    return f'''param(
    [switch]$Watch,
    [string]$TriggerUrl = "",
    [int]$IntervalSecunde = 12,
    [int]$Zile = 60,
    [string]$ServerUrl = "{server_url}",
    [string]$AgentToken = "{token}"
)

if ($TriggerUrl -match "watch") {{ $Watch = $true }}

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Net.Http

$ConfigPath = Join-Path $PSScriptRoot "agent_config.json"

function Write-Info($msg) {{
    $ts = (Get-Date).ToString("HH:mm:ss")
    Write-Host "[$ts] $msg" -ForegroundColor Cyan
}}

function Write-Ok($msg) {{
    $ts = (Get-Date).ToString("HH:mm:ss")
    Write-Host "[$ts] $msg" -ForegroundColor Green
}}

function Write-Err($msg) {{
    $ts = (Get-Date).ToString("HH:mm:ss")
    Write-Host "[$ts] EROARE: $msg" -ForegroundColor Red
}}

function Select-AnafCertificate {{
    $certs = @(Get-ChildItem -Path Cert:\\CurrentUser\\My | Where-Object {{ $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) }} | Sort-Object NotAfter -Descending)
    if ($certs.Count -eq 0) {{
        throw "Nu a fost gasit niciun certificat digital valid cu cheie privata in CurrentUser\\My. Conecteaza stick-ul USB si asigura-te ca driverul token-ului este pornit."
    }}

    if (Test-Path $ConfigPath) {{
        try {{
            $cfg = Get-Content $ConfigPath -Raw | ConvertFrom-Json
            if ($cfg.Thumbprint) {{
                $found = $certs | Where-Object {{ $_.Thumbprint -eq $cfg.Thumbprint }} | Select-Object -First 1
                if ($found) {{ return $found }}
            }}
        }} catch {{}}
    }}

    if ($certs.Count -eq 1) {{
        $chosen = $certs[0]
    }} else {{
        Write-Host ""
        Write-Host "Certificate digitale disponibile:" -ForegroundColor Yellow
        for ($i = 0; $i -lt $certs.Count; $i++) {{
            $c = $certs[$i]
            Write-Host ("  [{{0}}] {{1}} (Expira: {{2}}, Serial: {{3}})" -f ($i + 1), $c.Subject, $c.NotAfter.ToString("yyyy-MM-dd"), $c.SerialNumber)
        }}
        $idxRaw = Read-Host "Alege numarul certificatului ANAF (implicit 1)"
        $idx = 1
        if ($idxRaw -match "^\\d+$") {{ $idx = [int]$idxRaw }}
        if ($idx -lt 1 -or $idx -gt $certs.Count) {{ $idx = 1 }}
        $chosen = $certs[$idx - 1]
    }}

    @{{ Thumbprint = $chosen.Thumbprint; Subject = $chosen.Subject }} | ConvertTo-Json | Set-Content -Path $ConfigPath -Encoding UTF8
    return $chosen
}}

function Invoke-ServerJson($method, $path, $bodyObj = $null) {{
    $headers = @{{ "Authorization" = "Bearer $AgentToken"; "Accept" = "application/json" }}
    $uri = "$($ServerUrl.TrimEnd('/'))$path"
    if ($bodyObj -ne $null) {{
        $json = $bodyObj | ConvertTo-Json -Depth 10
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
        $resp = Invoke-WebRequest -Uri $uri -Method $method -Headers $headers -Body $bytes -ContentType "application/json; charset=utf-8" -UseBasicParsing -TimeoutSec 45
    }} else {{
        $resp = Invoke-WebRequest -Uri $uri -Method $method -Headers $headers -UseBasicParsing -TimeoutSec 45
    }}
    $raw = [string]$resp.Content
    if ($raw.TrimStart().StartsWith("<")) {{
        throw "Serverul ($uri) a returnat pagina HTML (probabil Cloudflare Access login) in loc de JSON. Adaugati regula Bypass pentru /anaf/spv/agent/* in Cloudflare Access."
    }}
    return ($raw | ConvertFrom-Json)
}}

function Upload-DocumentToServer($idMesaj, $filePath, $serialCert) {{
    $uri = "$($ServerUrl.TrimEnd('/'))/anaf/spv/agent/incarca/"
    $client = New-Object System.Net.Http.HttpClient
    $client.Timeout = [TimeSpan]::FromSeconds(60)
    $client.DefaultRequestHeaders.Authorization = New-Object System.Net.Http.AuthenticationHeaderValue("Bearer", $AgentToken)

    $multipart = New-Object System.Net.Http.MultipartFormDataContent
    $multipart.Add((New-Object System.Net.Http.StringContent([string]$idMesaj)), "id_mesaj")
    $multipart.Add((New-Object System.Net.Http.StringContent([string]$serialCert)), "serial_certificat")
    $fileName = [System.IO.Path]::GetFileName($filePath)
    $fileBytes = [System.IO.File]::ReadAllBytes($filePath)
    $byteContent = New-Object System.Net.Http.ByteArrayContent(,$fileBytes)
    $multipart.Add($byteContent, "fisier", $fileName)

    $resp = $client.PostAsync($uri, $multipart).Result
    $txt = $resp.Content.ReadAsStringAsync().Result
    $client.Dispose()
    if (-not $resp.IsSuccessStatusCode -or $txt.TrimStart().StartsWith("<")) {{
        throw "Upload esuat HTTP $([int]$resp.StatusCode): $($txt.Substring(0, [Math]::Min(250, $txt.Length)))"
    }}
}}

function Invoke-AnafJson($url, $cert) {{
    $resp = Invoke-WebRequest -Uri $url -Certificate $cert -Method Get -UseBasicParsing -TimeoutSec 60
    if (-not $resp.Content) {{ return $null }}
    return ($resp.Content | ConvertFrom-Json)
}}

function Download-AnafMessage($idMesaj, $cert, $serialCert) {{
    $url = "https://webserviced.anaf.ro/SPVWS2/rest/descarcare?id=$idMesaj"
    $tmp = Join-Path $env:TEMP "spv_$idMesaj.bin"
    if (Test-Path $tmp) {{ Remove-Item $tmp -Force }}
    $resp = Invoke-WebRequest -Uri $url -Certificate $cert -Method Get -UseBasicParsing -OutFile $tmp -PassThru -TimeoutSec 90
    if (-not (Test-Path $tmp)) {{ return }}

    $bytes = [System.IO.File]::ReadAllBytes($tmp)
    if ($bytes.Length -lt 4) {{ Remove-Item $tmp -Force; return }}

    $ext = ".bin"
    if ($bytes[0] -eq 0x25 -and $bytes[1] -eq 0x50 -and $bytes[2] -eq 0x44 -and $bytes[3] -eq 0x46) {{
        $ext = ".pdf"
    }} elseif ($bytes[0] -eq 0x50 -and $bytes[1] -eq 0x4B) {{
        $ext = ".zip"
    }} elseif ($bytes[0] -eq 0x7B) {{
        # Raspuns JSON de eroare
        $errTxt = [System.Text.Encoding]::UTF8.GetString($bytes)
        Remove-Item $tmp -Force
        Write-Err "ANAF descarcare $idMesaj`: $errTxt"
        return
    }}

    $namedPath = Join-Path $env:TEMP "spv_$idMesaj$ext"
    Move-Item -Path $tmp -Destination $namedPath -Force
    try {{
        Upload-DocumentToServer -idMesaj $idMesaj -filePath $namedPath -serialCert $serialCert
        Write-Ok "Descarcat si trimis pe server documentul SPV #$idMesaj ($ext, $($bytes.Length) B)"
    }} finally {{
        if (Test-Path $namedPath) {{ Remove-Item $namedPath -Force }}
    }}
}}

function Sync-MesajeSPV($cert, $zileSync = 60) {{
    Write-Info "Interogare ANAF SPVWS2 listaMesaje (ultimele $zileSync zile)..."
    $data = Invoke-AnafJson -url "https://webserviced.anaf.ro/SPVWS2/rest/listaMesaje?zile=$zileSync" -cert $cert
    if ($null -eq $data) {{
        Write-Info "Raspuns gol de la ANAF."
        return
    }}
    if ($data.eroare) {{
        Write-Err "ANAF listaMesaje: $($data.eroare)"
        return
    }}
    $mesaje = @()
    if ($data.mesaje) {{ $mesaje = @($data.mesaje) }}
    Write-Info "Gasite $($mesaje.Count) mesaje in SPV. Sincronizez cu serverul..."

    $rez = Invoke-ServerJson -method "POST" -path "/anaf/spv/agent/mesaje/" -bodyObj @{{
        mesaje = $mesaje
        serial_certificat = $cert.SerialNumber
    }}
    Write-Ok "Server actualizat: $($rez.noi) noi, $($rez.actualizate) existente, $($rez.de_descarcat.Count) fisiere de descarcat."
    foreach ($idMsg in $rez.de_descarcat) {{
        try {{
            Download-AnafMessage -idMesaj $idMsg -cert $cert -serialCert $cert.SerialNumber
        }} catch {{
            Write-Err "La descarcarea mesajului $idMsg`: $($_.Exception.Message)"
        }}
    }}
}}

function Process-ServerQueue($cert) {{
    $comenziRez = Invoke-ServerJson -method "GET" -path "/anaf/spv/agent/comenzi/"
    $comenzi = @()
    if ($comenziRez.comenzi) {{ $comenzi = @($comenziRez.comenzi) }}
    if ($comenzi.Count -eq 0) {{ return $false }}

    $trimiseNoi = $false
    foreach ($cmd in $comenzi) {{
        Write-Info "Procesez comanda #$($cmd.id): $($cmd.tip) pentru CUI $($cmd.cif)..."
        try {{
            if ($cmd.tip -eq "sync_mesaje") {{
                $z = if ($cmd.zile) {{ [int]$cmd.zile }} else {{ $Zile }}
                Sync-MesajeSPV -cert $cert -zileSync $z
                Invoke-ServerJson -method "POST" -path "/anaf/spv/agent/raport-cerere/" -bodyObj @{{
                    cerere_id = $cmd.id
                    stare = "finalizata"
                    mesaj = "Sincronizare completa ($z zile)."
                }} | Out-Null
            }} else {{
                $tipEnc = [System.Uri]::EscapeDataString($cmd.tip)
                $cif = $cmd.cif
                $urlCerere = "https://webserviced.anaf.ro/SPVWS2/rest/cerere?tip=$tipEnc&cui=$cif"
                $respCerere = Invoke-AnafJson -url $urlCerere -cert $cert
                if ($respCerere.eroare) {{
                    throw "$($respCerere.eroare)"
                }}
                $idSol = ""
                if ($respCerere.id_solicitare) {{ $idSol = [string]$respCerere.id_solicitare }}
                Invoke-ServerJson -method "POST" -path "/anaf/spv/agent/raport-cerere/" -bodyObj @{{
                    cerere_id = $cmd.id
                    stare = "trimisa"
                    id_solicitare = $idSol
                    mesaj = "Cerere inregistrata la ANAF (ID $idSol). Se verifica periodic aparitia PDF-ului in mesaje."
                }} | Out-Null
                $trimiseNoi = $true
                Write-Ok "Cerere ANAF trimisa (id_solicitare=$idSol)."
            }}
        }} catch {{
            $errMsg = $_.Exception.Message
            Write-Err $errMsg
            try {{
                Invoke-ServerJson -method "POST" -path "/anaf/spv/agent/raport-cerere/" -bodyObj @{{
                    cerere_id = $cmd.id
                    stare = "eroare"
                    mesaj = $errMsg
                }} | Out-Null
            }} catch {{}}
        }}
    }}
    return $trimiseNoi
}}

Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host "  Agent SPV ANAF -> Contabilitate ($ServerUrl)" -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Cyan

$cert = Select-AnafCertificate
Write-Ok "Certificat selectat: $($cert.Subject) [Serial: $($cert.SerialNumber)]"

# Sincronizare initiala la pornire
$areEroare = $false
try {{
    $cerereTrimisa = Process-ServerQueue -cert $cert
    Sync-MesajeSPV -cert $cert -zileSync $Zile
    if ($cerereTrimisa -and -not $Watch) {{
        Write-Info "Cererea a fost trimisa la ANAF. Astept 15 secunde pentru generarea PDF-ului si reverific..."
        Start-Sleep -Seconds 15
        Sync-MesajeSPV -cert $cert -zileSync 7
    }}
}} catch {{
    $areEroare = $true
    Write-Err $_.Exception.Message
}}

if (-not $Watch) {{
    if ($areEroare) {{
        Write-Host "Apasa Enter pentru a inchide..."
        Read-Host | Out-Null
    }} else {{
        Write-Ok "Sincronizare finalizata. Fereastra se inchide in 4 secunde..."
        Start-Sleep -Seconds 4
    }}
    exit 0
}}

Write-Info "Mod supraveghere activ (verifica comenzi din aplicatie la fiecare $IntervalSecunde s). Apasa Ctrl+C pentru oprire."
$ticks = 0
while ($true) {{
    Start-Sleep -Seconds $IntervalSecunde
    $ticks++
    try {{
        Process-ServerQueue -cert $cert
        # La fiecare ~3 minute refacem un listaMesaje ca sa prindem PDF-urile generate asincron de ANAF
        if (($ticks % 15) -eq 0) {{
            Sync-MesajeSPV -cert $cert -zileSync 7
        }}
    }} catch {{
        Write-Err $_.Exception.Message
    }}
}}
'''


@firma_necesara
def spv_fiscal(request):
    tip = request.GET.get('tip', '').strip()
    q = request.GET.get('q', '').strip()

    token_obj = TokenAgentSPV.objects.filter(user=request.user, activ=True).first()
    cereri = list(CerereSPVFiscal.objects.filter(firma=request.firma)[:20])

    qs = MesajSPVFiscal.objects.filter(firma=request.firma)
    if tip:
        qs = qs.filter(tip=tip)
    if q:
        qs = qs.filter(
            Q(detalii__icontains=q)
            | Q(id_mesaj__icontains=q)
            | Q(id_solicitare__icontains=q)
            | Q(tip__icontains=q)
            | Q(nume_fisier__icontains=q)
        )
    mesaje = list(qs[:100])
    tipuri_existente = sorted({
        t for t in MesajSPVFiscal.objects.filter(firma=request.firma).values_list('tip', flat=True) if t
    })

    return inertia_render(request, 'Efactura/SpvFiscal', {
        'agent': {
            'hasToken': bool(token_obj),
            'tokenPreview': f'{token_obj.token[:8]}…{token_obj.token[-4:]}' if token_obj else '',
            'ultimaActivitate': (
                token_obj.ultima_activitate.isoformat()
                if (token_obj and token_obj.ultima_activitate)
                else None
            ),
        },
        'tipuriCereri': [[k, v] for k, v in CerereSPVFiscal.TIPURI],
        'cereri': [
            {
                'id': c.pk,
                'tip': c.tip,
                'tip_display': c.get_tip_display(),
                'stare': c.stare,
                'stare_display': c.get_stare_display(),
                'id_solicitare': c.id_solicitare,
                'mesaj': c.mesaj,
                'creat_la': c.creat_la.isoformat(),
            }
            for c in cereri
        ],
        'mesaje': [
            {
                'id': m.pk,
                'id_mesaj': m.id_mesaj,
                'id_solicitare': m.id_solicitare,
                'tip': m.tip,
                'data': (m.data_creare.isoformat() if m.data_creare else m.data_creare_text),
                'detalii': m.detalii,
                'has_fisier': bool(m.fisier),
                'nume_fisier': m.nume_fisier,
                'is_pdf': m.is_pdf,
                'in_dosar': bool(m.document_dosar_id),
            }
            for m in mesaje
        ],
        'tip': tip,
        'q': q,
        'tipuriExistente': tipuri_existente,
    })


@firma_necesara
@require_POST
def spv_genereaza_token(request):
    TokenAgentSPV.objects.filter(user=request.user, activ=True).update(activ=False)
    TokenAgentSPV.objects.create(
        user=request.user,
        nume='PC Windows (Stick USB)',
        token=TokenAgentSPV.genereaza_token(),
        activ=True,
    )
    messages.success(request, 'Token nou de sincronizare generat. Descarcă pachetul Agent Windows (.zip).')
    return redirect('efactura:spv_fiscal')


@firma_necesara
def spv_descarca_agent_zip(request):
    tok = TokenAgentSPV.objects.filter(user=request.user, activ=True).first()
    if not tok:
        tok = TokenAgentSPV.objects.create(
            user=request.user,
            nume='PC Windows (Stick USB)',
            token=TokenAgentSPV.genereaza_token(),
            activ=True,
        )
    server_url = request.build_absolute_uri('/').rstrip('/')
    ps1_src = _build_ps1_script(server_url, tok.token)
    bat_watch = '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0AgentSPV_ANAF.ps1" -Watch\r\npause\r\n'
    bat_once = '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0AgentSPV_ANAF.ps1"\r\n'
    bat_install_proto = (
        '@echo off\r\n'
        'set "DIR=%~dp0"\r\n'
        'if "%DIR:~-1%"=="\\" set "DIR=%DIR:~0,-1%"\r\n'
        'reg add "HKCU\\Software\\Classes\\contaspv" /ve /d "URL:Agent SPV ANAF" /f >nul\r\n'
        'reg add "HKCU\\Software\\Classes\\contaspv" /v "URL Protocol" /d "" /f >nul\r\n'
        'reg add "HKCU\\Software\\Classes\\contaspv\\DefaultIcon" /ve /d "powershell.exe,0" /f >nul\r\n'
        'reg add "HKCU\\Software\\Classes\\contaspv\\shell\\open\\command" /ve /d "powershell.exe -NoProfile -ExecutionPolicy Bypass -File \\"%DIR%\\AgentSPV_ANAF.ps1\\" -TriggerUrl \\"%%1\\"" /f >nul\r\n'
        'echo Protocolul contaspv:// a fost instalat pentru utilizatorul curent.\r\n'
        'echo Acum puteti lansa Agentul direct cu 1 click din browser (Mesaje ^& Fise SPV).\r\n'
        'pause\r\n'
    )
    readme = (
        f'Agent local SPV ANAF pentru {server_url}\r\n'
        '====================================================\r\n'
        '1. Extrage toate fisierele din acest ZIP intr-un folder fix (ex. C:\\AgentSPV).\r\n'
        '2. (Optional, recomandat) Ruleaza o singura data "Instaleaza_Protocol_Browser.bat"\r\n'
        '   pentru a putea lansa Agentul direct din browser cu butonul "Ruleaza Agentul (1 click)".\r\n'
        '   (Nu necesita drepturi de administrator.)\r\n'
        '3. Conecteaza stick-ul USB cu certificatul digital calificat.\r\n'
        '4. Moduri de rulare:\r\n'
        '   - Din browser: click pe "Ruleaza Agentul (1 click)" (se inchide singur dupa sync)\r\n'
        '   - Manual o data: "Sincronizeaza_O_Data.bat"\r\n'
        '   - Supraveghere continua: "Porneste_Agent_SPV.bat"\r\n'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('AgentSPV_ANAF.ps1', ps1_src.encode('utf-8-sig'))
        zf.writestr('Porneste_Agent_SPV.bat', bat_watch.encode('utf-8'))
        zf.writestr('Sincronizeaza_O_Data.bat', bat_once.encode('utf-8'))
        zf.writestr('Instaleaza_Protocol_Browser.bat', bat_install_proto.encode('utf-8'))
        zf.writestr('Instructiuni.txt', readme.encode('utf-8'))
    buf.seek(0)
    resp = HttpResponse(buf.getvalue(), content_type='application/zip')
    resp['Content-Disposition'] = 'attachment; filename="AgentSPV_ANAF_Windows.zip"'
    return resp


@firma_necesara
@require_POST
def spv_solicita(request):
    body = payload_dict(request)
    tip = str(body.get('tip') or '').strip()
    valid = {k for k, _ in CerereSPVFiscal.TIPURI}
    if tip not in valid:
        messages.error(request, 'Tip de cerere SPV necunoscut.')
        return redirect('efactura:spv_fiscal')
    try:
        zile = max(1, min(60, int(body.get('zile') or 60)))
    except (TypeError, ValueError):
        zile = 60

    c = CerereSPVFiscal.objects.create(
        firma=request.firma,
        tip=tip,
        zile=zile,
        stare='asteapta_agent',
        creat_de=request.user,
    )
    messages.success(
        request,
        f'Solicitare „{c.get_tip_display()}” pusă în coadă. Asigură-te că Agentul SPV cu stick-ul USB este pornit pe PC.',
    )
    return redirect('efactura:spv_fiscal')


@firma_necesara
@require_POST
def spv_cerere_sterge(request, pk):
    c = get_object_or_404(CerereSPVFiscal, pk=pk, firma=request.firma)
    c.delete()
    messages.success(request, 'Cerere ștearsă.')
    return redirect('efactura:spv_fiscal')


@firma_necesara
def spv_fisier(request, pk):
    m = get_object_or_404(MesajSPVFiscal, pk=pk, firma=request.firma)
    if not m.fisier:
        raise Http404('Documentul nu a fost încă descărcat.')
    tip = mimetypes.guess_type(m.nume_fisier or m.fisier.name)[0] or 'application/octet-stream'
    return FileResponse(m.fisier.open('rb'), content_type=tip, filename=m.nume_fisier or None)


@firma_necesara
@require_POST
def spv_in_dosar(request, pk):
    m = get_object_or_404(MesajSPVFiscal, pk=pk, firma=request.firma)
    if not m.fisier:
        messages.error(request, 'Documentul nu are fișier descărcat încă.')
        return redirect('efactura:spv_fiscal')
    if m.document_dosar_id:
        messages.info(request, 'Documentul există deja în Dosarul contabil.')
        return redirect('efactura:spv_fiscal')

    data_doc = (m.data_creare.date() if m.data_creare else dt.date.today())
    luna = data_doc.replace(day=1)
    fname = m.nume_fisier or f'spv_{m.id_mesaj}.pdf'
    with m.fisier.open('rb') as fp:
        content = fp.read()
    doc = DocumentContabil.objects.create(
        firma=request.firma,
        luna=luna,
        tip='taxe',
        fisier=ContentFile(content, name=fname),
        nume_original=fname[:255],
        descriere=f'ANAF SPV · {m.tip}: {m.detalii}'[:255],
        partener='ANAF SPV',
        data_document=data_doc,
        numar=m.id_mesaj[:60],
        sursa='incarcare',
        incarcat_de=request.user,
    )
    m.document_dosar = doc
    m.save(update_fields=['document_dosar'])
    messages.success(request, f'Adăugat în Dosarul contabil pentru {luna:%m.%Y}.')
    return redirect('efactura:spv_fiscal')


# ── Endpoint-uri API pentru Agentul local Windows ──────────────────────────

@_agent_auth
def agent_comenzi(request):
    firme_map = {f.pk: f for f in firme_pentru(request.user)}
    qs = CerereSPVFiscal.objects.filter(
        firma_id__in=firme_map.keys(),
        stare='asteapta_agent',
    ).select_related('firma').order_by('creat_la')
    return JsonResponse({
        'comenzi': [
            {
                'id': c.pk,
                'firma_id': c.firma_id,
                'cif': c.firma.cif,
                'tip': c.tip,
                'zile': c.zile,
            }
            for c in qs
        ]
    })


@_agent_auth
@require_POST
def agent_raport_cerere(request):
    try:
        body = json.loads(request.body.decode('utf-8')) if request.body else {}
    except ValueError:
        return JsonResponse({'error': 'JSON invalid.'}, status=400)

    firme_ids = set(firme_pentru(request.user).values_list('pk', flat=True))
    c = get_object_or_404(CerereSPVFiscal, pk=body.get('cerere_id'), firma_id__in=firme_ids)
    stare = str(body.get('stare') or '')
    if stare in {k for k, _ in CerereSPVFiscal.STARI}:
        c.stare = stare
    if body.get('id_solicitare'):
        c.id_solicitare = str(body['id_solicitare'])[:64]
    if body.get('mesaj') is not None:
        c.mesaj = str(body['mesaj'])[:1000]
    c.save(update_fields=['stare', 'id_solicitare', 'mesaj', 'actualizat_la'])
    return JsonResponse({'ok': True})


@_agent_auth
@require_POST
def agent_mesaje(request):
    try:
        body = json.loads(request.body.decode('utf-8')) if request.body else {}
    except ValueError:
        return JsonResponse({'error': 'JSON invalid.'}, status=400)

    firme_list = list(firme_pentru(request.user))
    by_cif = {normalize_cif(f.cif): f for f in firme_list}
    serial = str(body.get('serial_certificat') or '')[:120]
    mesaje_raw = body.get('mesaje') or []

    noi = actualizate = 0
    de_descarcat = []
    for item in mesaje_raw:
        if not isinstance(item, dict):
            continue
        id_m = str(item.get('id') or '').strip()
        if not id_m:
            continue
        cif_m = normalize_cif(item.get('cif') or '')
        if cif_m:
            firma = by_cif.get(cif_m)
        else:
            firma = firme_list[0] if len(firme_list) == 1 else None
        if not firma:
            continue

        tip_m = str(item.get('tip') or '')[:80]
        detalii_m = str(item.get('detalii') or '')
        data_txt = str(item.get('data_creare') or '')[:40]
        id_sol = str(item.get('id_solicitare') or '')[:64]
        dt_obj = _parse_spv_date(data_txt)

        obj, created = MesajSPVFiscal.objects.get_or_create(
            firma=firma,
            id_mesaj=id_m,
            defaults={
                'id_solicitare': id_sol,
                'tip': tip_m,
                'cif': cif_m,
                'data_creare': dt_obj,
                'data_creare_text': data_txt,
                'detalii': detalii_m,
                'serial_certificat': serial,
            },
        )
        if created:
            noi += 1
        else:
            actualizate += 1
            if id_sol and not obj.id_solicitare:
                obj.id_solicitare = id_sol
                obj.save(update_fields=['id_solicitare'])

        if not obj.fisier:
            de_descarcat.append(id_m)

    return JsonResponse({
        'noi': noi,
        'actualizate': actualizate,
        'de_descarcat': de_descarcat,
    })


@_agent_auth
@require_POST
def agent_incarca(request):
    id_m = str(request.POST.get('id_mesaj') or '').strip()
    fisier = request.FILES.get('fisier')
    if not id_m or not fisier:
        return JsonResponse({'error': 'id_mesaj și fisier sunt obligatorii.'}, status=400)

    firme_ids = set(firme_pentru(request.user).values_list('pk', flat=True))
    m = get_object_or_404(MesajSPVFiscal, id_mesaj=id_m, firma_id__in=firme_ids)
    if m.fisier:
        m.fisier.delete(save=False)
    m.fisier = fisier
    m.nume_fisier = (fisier.name or f'spv_{id_m}.pdf')[:255]
    if request.POST.get('serial_certificat'):
        m.serial_certificat = str(request.POST['serial_certificat'])[:120]
    m.save(update_fields=['fisier', 'nume_fisier', 'serial_certificat'])

    if m.id_solicitare:
        CerereSPVFiscal.objects.filter(
            firma_id=m.firma_id,
            id_solicitare=m.id_solicitare,
            stare='trimisa',
        ).update(stare='finalizata')

    return JsonResponse({'ok': True, 'mesaj_id': m.pk})
