import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { AlertCircle, ArrowLeft, Check, Copy, Download, FileText } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Separator } from "@/components/ui/separator"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PageHeader } from "@/components/PageHeader"
import { mapDjangoBadgeTone, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtDateTime, fmtMoney } from "@/lib/format"

interface Props {
  d: {
    id: number
    tip: string
    numar_factura: string
    id_anaf: string
    id_solicitare: string
    data_creare: string | null
    primita: boolean
    has_zip: boolean
    stare: string
    stare_display: string
    stare_plata: [string, string]
    platita_la: string | null
    platit: string
    restant: string
    eroare: string
    detalii: string
  }
  det: {
    de_plata: string
    moneda: string
    furnizor_nume: string
    furnizor_cif: string
    furnizor_adresa: string
    beneficiar_nume: string
    beneficiar_cif: string
    beneficiar_adresa: string
    data_emitere: string | null
    valoare_fara_tva: string
    valoare_tva: string
    note: string[]
    linii: {
      denumire: string
      cantitate: string
      um: string
      pret_unitar: string
      cota_tva: string
      valoare: string
    }[]
    plata: {
      scadenta: string | null
      titular: string
      termeni: string[]
      nota: string[]
      conturi: {
        mod: string
        cod: string
        iban: string
        bic: string
        banca: string
        referinta: string
      }[]
    }
  } | null
  potriviri: {
    tranzactie_id: number
    data: string
    banca: string
    suma: string
  }[]
}

function CopyButton({ text, label = "Copiază" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false)

  function handleCopy() {
    if (!text) return
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(() => {
        setCopied(true)
        setTimeout(() => setCopied(false), 1400)
      })
    } else {
      const ta = document.createElement("textarea")
      ta.value = text
      document.body.appendChild(ta)
      ta.select()
      document.execCommand("copy")
      ta.remove()
      setCopied(true)
      setTimeout(() => setCopied(false), 1400)
    }
  }

  return (
    <Button type="button" variant="outline" size="sm" onClick={handleCopy}>
      {copied ? <Check className="size-3.5 text-emerald-600" /> : <Copy className="size-3.5" />}
      {copied ? "Copiat" : label}
    </Button>
  )
}

export default function DocumentDetaliu({ d, det, potriviri }: Props) {
  const today = new Date().toISOString().slice(0, 10)
  const [dataPlata, setDataPlata] = useState(today)

  const title = `${d.tip ? d.tip.toLowerCase().replace(/(^|\s)\S/g, (s) => s.toUpperCase()) : "Document"} ${d.numar_factura || ""}`.trim()

  return (
    <AppLayout>
      <Head title={`${d.numar_factura || d.id_anaf} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Documente ANAF", href: "/anaf/documente/" },
          { label: d.numar_factura || d.id_anaf },
        ]}
        title={title}
        subtitle={`ID ANAF ${d.id_anaf}${d.id_solicitare ? ` · index încărcare ${d.id_solicitare}` : ""}${d.data_creare ? ` · în SPV din ${fmtDateTime(d.data_creare)}` : ""}`}
        actions={
          <>
            {d.primita && d.has_zip && (
              <StatusBadge tone={mapDjangoBadgeTone(d.stare_plata[0])}>
                {d.stare_plata[1]}
              </StatusBadge>
            )}
            <StatusBadge
              tone={d.stare === "parsat" ? "ok" : d.stare === "eroare" ? "bad" : "mute"}
            >
              {d.stare_display}
            </StatusBadge>
          </>
        }
      />

      {d.eroare && (
        <Alert variant="destructive">
          <AlertCircle className="size-4" />
          <AlertDescription>
            <pre className="whitespace-pre-wrap text-xs font-mono">{d.eroare}</pre>
          </AlertDescription>
        </Alert>
      )}
      {d.detalii && !d.numar_factura && (
        <Alert>
          <AlertDescription>{d.detalii}</AlertDescription>
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_300px] items-start">
        <div className="space-y-6 min-w-0">
          {det ? (
            <>
              <Card>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 border-b py-4">
                  <CardTitle className="text-base">Date de plată</CardTitle>
                  {d.primita &&
                    (d.platita_la ? (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          router.post(`/anaf/documente/${d.id}/plata/`, { anuleaza: "1" })
                        }
                      >
                        Anulează „plătită”
                      </Button>
                    ) : (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault()
                          router.post(`/anaf/documente/${d.id}/plata/`, { data: dataPlata })
                        }}
                        className="flex items-center gap-2"
                      >
                        <Input
                          type="date"
                          value={dataPlata}
                          onChange={(e) => setDataPlata(e.target.value)}
                          aria-label="Data plății"
                          className="h-8 w-[150px]"
                        />
                        <Button type="submit" size="sm">
                          Marchează plătită
                        </Button>
                      </form>
                    ))}
                </CardHeader>
                <CardContent className="pt-5 space-y-4">
                  <div className="grid gap-4 sm:grid-cols-3">
                    <div>
                      <div className="text-xs text-muted-foreground">De plătit</div>
                      <div className="text-xl font-semibold">
                        {fmtMoney(det.de_plata, det.moneda)}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs text-muted-foreground">Scadență</div>
                      <div className="text-base font-semibold">
                        {det.plata.scadenta ? fmtDate(det.plata.scadenta) : "nespecificată"}
                      </div>
                      {d.primita && (
                        <div className="mt-1">
                          <StatusBadge tone={mapDjangoBadgeTone(d.stare_plata[0])}>
                            {d.stare_plata[1]}
                          </StatusBadge>
                        </div>
                      )}
                    </div>
                    <div>
                      <div className="text-xs text-muted-foreground">Beneficiar plată</div>
                      <div className="font-semibold">
                        {det.plata.titular || det.furnizor_nume}
                      </div>
                    </div>
                  </div>

                  {det.plata.conturi.length > 0 ? (
                    det.plata.conturi.map((c, idx) => (
                      <div key={idx} className="rounded-lg border p-3.5 space-y-2.5">
                        <div className="flex items-center justify-between">
                          <StatusBadge tone="info">
                            {c.mod || "Mijloc de plată"}
                          </StatusBadge>
                          {c.cod && (
                            <span className="text-xs text-muted-foreground">cod {c.cod}</span>
                          )}
                        </div>
                        {c.iban && (
                          <div className="flex items-center justify-between gap-2">
                            <div className="min-w-0">
                              <div className="text-xs text-muted-foreground">IBAN</div>
                              <div className="font-mono text-base font-semibold break-all">
                                {c.iban}
                              </div>
                            </div>
                            <CopyButton text={c.iban} />
                          </div>
                        )}
                        <div className="grid gap-2 sm:grid-cols-2">
                          {c.bic && (
                            <div>
                              <div className="text-xs text-muted-foreground">BIC / bancă</div>
                              <div className="text-sm">
                                {c.bic}
                                {c.banca ? ` · ${c.banca}` : ""}
                              </div>
                            </div>
                          )}
                          {c.referinta && (
                            <div>
                              <div className="text-xs text-muted-foreground">Referință plată</div>
                              <div className="flex items-center gap-2">
                                <span className="font-semibold text-sm">{c.referinta}</span>
                                <CopyButton text={c.referinta} />
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  ) : (
                    <Alert className="border-amber-200 bg-amber-50/70 dark:border-amber-800/60 dark:bg-amber-950/40">
                      <AlertDescription>
                        Factura nu conține un cont bancar. Contactează furnizorul pentru datele de
                        plată.
                      </AlertDescription>
                    </Alert>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <CopyButton text={det.de_plata} label="Copiază suma" />
                    {d.numar_factura && (
                      <CopyButton text={d.numar_factura} label="Copiază nr. factură" />
                    )}
                  </div>

                  {potriviri.length > 0 && (
                    <div className="rounded-lg border p-3.5 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <strong className="text-sm">Plăți asociate din extrase</strong>
                        <StatusBadge tone={Number(d.restant) > 0 ? "warn" : "ok"}>
                          Plătit {fmtMoney(d.platit)} din {fmtMoney(det.de_plata)}
                          {Number(d.restant) > 0 ? ` · restant ${fmtMoney(d.restant)}` : ""}
                        </StatusBadge>
                      </div>
                      {potriviri.map((pl) => (
                        <div
                          key={pl.tranzactie_id}
                          className="flex justify-between text-sm border-t pt-1.5"
                        >
                          <Link
                            href={`/banca/tranzactii/${pl.tranzactie_id}/`}
                            className="text-primary hover:underline"
                          >
                            {fmtDate(pl.data)} · {pl.banca}
                          </Link>
                          <span className="font-medium">{fmtMoney(pl.suma)}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {det.plata.termeni.map((t, i) => (
                    <p key={i} className="text-sm text-muted-foreground">
                      <strong>Termeni de plată:</strong> {t}
                    </p>
                  ))}
                  {det.plata.nota.map((n, i) => (
                    <p key={i} className="text-sm text-muted-foreground">
                      <strong>Mențiune:</strong> {n}
                    </p>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardContent className="pt-6 space-y-3 text-sm">
                  <div>
                    <div className="text-xs text-muted-foreground">Furnizor</div>
                    <div className="font-semibold">
                      {det.furnizor_nume}{" "}
                      <span className="font-normal text-muted-foreground">
                        ({det.furnizor_cif})
                      </span>
                    </div>
                    <div className="text-muted-foreground">{det.furnizor_adresa}</div>
                  </div>
                  <div>
                    <div className="text-xs text-muted-foreground">Beneficiar</div>
                    <div className="font-semibold">
                      {det.beneficiar_nume}{" "}
                      <span className="font-normal text-muted-foreground">
                        ({det.beneficiar_cif})
                      </span>
                    </div>
                    <div className="text-muted-foreground">{det.beneficiar_adresa}</div>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    Emisă {fmtDate(det.data_emitere)}
                  </div>
                </CardContent>
              </Card>

              <Card className="overflow-hidden">
                <CardContent className="p-0">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="px-5">Denumire</TableHead>
                        <TableHead className="text-right">Cant.</TableHead>
                        <TableHead>U.M.</TableHead>
                        <TableHead className="text-right">Preț</TableHead>
                        <TableHead className="text-right">TVA</TableHead>
                        <TableHead className="px-5 text-right">Valoare</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {det.linii.map((l, idx) => (
                        <TableRow key={idx}>
                          <TableCell className="px-5">{l.denumire}</TableCell>
                          <TableCell className="text-right">{l.cantitate}</TableCell>
                          <TableCell>{l.um}</TableCell>
                          <TableCell className="text-right">{l.pret_unitar}</TableCell>
                          <TableCell className="text-right">
                            {l.cota_tva ? `${l.cota_tva}%` : ""}
                          </TableCell>
                          <TableCell className="px-5 text-right font-semibold">
                            {fmtMoney(l.valoare)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>

                  <div className="ml-auto max-w-[360px] p-5 space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Total fără TVA</span>
                      <span>{fmtMoney(det.valoare_fara_tva)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">TVA</span>
                      <span>{fmtMoney(det.valoare_tva)}</span>
                    </div>
                    <Separator />
                    <div className="flex justify-between items-baseline pt-1">
                      <span className="font-semibold">De plată</span>
                      <span className="text-lg font-semibold">
                        {fmtMoney(det.de_plata, det.moneda)}
                      </span>
                    </div>
                  </div>
                  {det.note.map((n, i) => (
                    <div key={i} className="px-5 pb-4 text-sm text-muted-foreground">
                      {n}
                    </div>
                  ))}
                </CardContent>
              </Card>
            </>
          ) : (
            <Card>
              <CardContent className="py-8 text-center text-sm text-muted-foreground">
                Documentul nu a fost descărcat sau nu este o factură; detaliile apar după
                descărcare.
              </CardContent>
            </Card>
          )}
        </div>

        <aside>
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Documente</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {d.has_zip ? (
                <>
                  <Button className="w-full" asChild>
                    <a
                      href={`/anaf/documente/${d.id}/pdf/`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <FileText className="size-4" />
                      Deschide PDF
                    </a>
                  </Button>
                  <Button variant="outline" className="w-full" asChild>
                    <a href={`/anaf/documente/${d.id}/xml/`}>
                      <Download className="size-4" />
                      XML
                    </a>
                  </Button>
                  <Button variant="outline" className="w-full" asChild>
                    <a href={`/anaf/documente/${d.id}/zip/`}>
                      <Download className="size-4" />
                      ZIP semnat Ministerul Finanțelor
                    </a>
                  </Button>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">Nedescărcat încă.</p>
              )}
              <Button variant="ghost" className="w-full" asChild>
                <Link href="/anaf/documente/">
                  <ArrowLeft className="size-4" />
                  Înapoi la listă
                </Link>
              </Button>
              <p className="text-xs text-muted-foreground">
                Arhiva legală rămâne păstrată local; nu se șterge la sincronizări.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
