import { Head, Link, router, usePage } from "@inertiajs/react"
import { AlertCircle, Download, FileText, RefreshCw, Send } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { ConfirmButton } from "@/components/ConfirmButton"
import { PageHeader } from "@/components/PageHeader"
import { AnafChip, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtDateTime, fmtMoney } from "@/lib/format"
import type { SharedPageProps } from "@/types/inertia"

interface Props {
  f: {
    id: number
    tip: string
    tip_display: string
    numar_complet: string
    emisa: boolean
    stare_anaf: string
    mediu_trimitere: string
    moneda: string
    data_emitere: string
    data_scadenta: string | null
    client_denumire: string
    client_cif_tva: string
    factura_origine: { id: number; numar_complet: string } | null
    contract?: { id: number; numar: string } | null
    erori_anaf: string
    id_incarcare: string
    id_descarcare: string
    trimisa_la: string | null
    verificata_la: string | null
    retrimitere_posibila: boolean
    has_zip: boolean
  }
  calc: {
    defalcare: { cota: string; baza: string; tva: string }[]
    fara_tva: string
    tva: string
    total: string
  }
  linii: {
    id: number
    denumire: string
    cantitate: string
    um_display: string
    pret_unitar: string
    cota_tva: string
    valoare_neta: string
  }[]
}

export default function FacturaDetaliu({ f, calc, linii }: Props) {
  const { firma } = usePage<SharedPageProps>().props

  return (
    <AppLayout>
      <Head title={`${f.numar_complet} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Facturi emise", href: "/facturi/" },
          { label: f.numar_complet },
        ]}
        title={`${f.tip_display} ${f.numar_complet}`}
        actions={
          <>
            {f.mediu_trimitere === "test" && <StatusBadge tone="mute">mediu test</StatusBadge>}
            <AnafChip emisa={f.emisa} stare_anaf={f.stare_anaf} />
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <div className="space-y-6 min-w-0">
          <Card>
            <CardContent className="pt-6">
              <div className="flex flex-wrap gap-8">
                <div>
                  <div className="text-xs text-muted-foreground">Client</div>
                  <div className="font-semibold">{f.client_denumire}</div>
                  {f.client_cif_tva && (
                    <div className="text-sm text-muted-foreground">{f.client_cif_tva}</div>
                  )}
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Data emiterii</div>
                  <div className="font-semibold">{fmtDate(f.data_emitere)}</div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Scadență</div>
                  <div className="font-semibold">{fmtDate(f.data_scadenta)}</div>
                </div>
                {f.factura_origine && (
                  <div>
                    <div className="text-xs text-muted-foreground">Corectează</div>
                    <Link
                      href={`/facturi/${f.factura_origine.id}/`}
                      className="font-semibold text-primary hover:underline"
                    >
                      {f.factura_origine.numar_complet}
                    </Link>
                  </div>
                )}
                {f.contract && (
                  <div>
                    <div className="text-xs text-muted-foreground">Contract</div>
                    <Link
                      href={`/contracte/${f.contract.id}/`}
                      className="font-semibold text-primary hover:underline"
                    >
                      #{f.contract.numar}
                    </Link>
                  </div>
                )}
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
                  {linii.map((l) => (
                    <TableRow key={l.id}>
                      <TableCell className="px-5">{l.denumire}</TableCell>
                      <TableCell className="text-right">{l.cantitate}</TableCell>
                      <TableCell>{l.um_display}</TableCell>
                      <TableCell className="text-right">{l.pret_unitar}</TableCell>
                      <TableCell className="text-right">{l.cota_tva}%</TableCell>
                      <TableCell className="px-5 text-right font-semibold">
                        {fmtMoney(l.valoare_neta)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>

              <div className="ml-auto max-w-[360px] p-5 space-y-2 text-sm">
                {calc.defalcare.map((d) => (
                  <div key={d.cota} className="flex justify-between">
                    <span className="text-muted-foreground">
                      TVA {d.cota}% (bază {fmtMoney(d.baza)})
                    </span>
                    <span>{fmtMoney(d.tva)}</span>
                  </div>
                ))}
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Total fără TVA</span>
                  <span>{fmtMoney(calc.fara_tva)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Total TVA</span>
                  <span>{fmtMoney(calc.tva)}</span>
                </div>
                <Separator />
                <div className="flex justify-between items-baseline pt-1">
                  <span className="font-semibold">Total de plată</span>
                  <span className="text-lg font-semibold">
                    {fmtMoney(calc.total, f.moneda)}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">e-Factura ANAF</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {f.erori_anaf && (
                <Alert variant="destructive">
                  <AlertCircle className="size-4" />
                  <AlertDescription>
                    <pre className="whitespace-pre-wrap text-xs font-mono">{f.erori_anaf}</pre>
                  </AlertDescription>
                </Alert>
              )}

              {f.id_incarcare && (
                <p className="text-xs text-muted-foreground space-y-0.5">
                  Index încărcare {f.id_incarcare}
                  {f.id_descarcare && ` · ID descărcare ${f.id_descarcare}`}
                  {f.trimisa_la && (
                    <>
                      <br />
                      Trimisă {fmtDateTime(f.trimisa_la)}
                    </>
                  )}
                  {f.verificata_la && ` · verificată ${fmtDateTime(f.verificata_la)}`}
                </p>
              )}

              {f.retrimitere_posibila && (
                <ConfirmButton
                  label={
                    <>
                      <Send className="size-4" />
                      {f.stare_anaf === "netrimisa" ? "Trimite la ANAF" : "Retrimite la ANAF"}
                    </>
                  }
                  title="Trimiți factura la ANAF?"
                  description={
                    firma?.mediu_anaf === "prod"
                      ? "Mediul curent este PRODUCȚIE — factura nu se poate anula după transmitere."
                      : "Factura va fi trimisă în mediul de test (fără efect fiscal)."
                  }
                  confirmLabel="Trimite"
                  variant="default"
                  className="w-full"
                  onConfirm={() => router.post(`/facturi/${f.id}/trimite/`)}
                />
              )}

              {f.id_incarcare && f.stare_anaf === "in_prelucrare" && (
                <Button
                  variant="outline"
                  className="w-full"
                  onClick={() => router.post(`/facturi/${f.id}/stare/`)}
                >
                  <RefreshCw className="size-4" />
                  Verifică starea
                </Button>
              )}

              {f.stare_anaf === "netrimisa" && (
                <p className="text-xs text-muted-foreground">
                  Mediul curent al firmei:{" "}
                  <strong>{firma?.mediu_anaf === "prod" ? "Producție" : "Test"}</strong>.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Documente</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              <Button variant="outline" className="w-full" asChild>
                <a href={`/facturi/${f.id}/pdf/`} target="_blank" rel="noreferrer">
                  <FileText className="size-4" />
                  Deschide PDF
                </a>
              </Button>
              <Button variant="outline" className="w-full" asChild>
                <a href={`/facturi/${f.id}/xml/`}>
                  <Download className="size-4" />
                  Descarcă XML (UBL)
                </a>
              </Button>
              {f.has_zip && (
                <Button variant="outline" className="w-full" asChild>
                  <a href={`/facturi/${f.id}/zip/`}>
                    <Download className="size-4" />
                    Răspuns ANAF (ZIP semnat MF)
                  </a>
                </Button>
              )}
              {f.tip === "380" && f.stare_anaf === "ok" && (
                <Button variant="outline" className="w-full" asChild>
                  <Link href="/facturi/noua/">Emite storno</Link>
                </Button>
              )}
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
