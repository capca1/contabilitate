import { useEffect } from "react"
import { Head, Link, router, useForm } from "@inertiajs/react"
import { ExternalLink, Loader2, ScanText } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table"
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface Props {
  d: {
    id: number
    tip_display: string
    numar: string
    partener: string
    data_document: string | null
    nume_original: string
    suma: string | null
    procesare: string
    eroare_procesare: string
    citit_ocr: boolean
    text_ocr: string
    incomplet: boolean
  }
  initial: {
    tip: string
    directie: string
    numar: string
    partener: string
    cui_partener: string
    data_document: string
    suma: string
    moneda: string
    descriere: string
  }
  errors: Record<string, string>
  choices: {
    tipuri: [string, string][]
    directii: [string, string][]
  }
  alocari: {
    id: number
    tranzactie_id: number
    data: string
    banca: string
    contrapartida: string
    descriere: string
    suma: string
  }[]
  posibile: {
    tranzactie_id: number
    data: string
    suma: string
    moneda: string
    contrapartida: string
    descriere: string
    banca: string
    scor: number
    motiv: string
  }[]
  platit: string
  restant: string | null
  imagine: boolean
  pdf: boolean
}

export default function Document({
  d,
  initial,
  errors: serverErrors,
  choices,
  alocari,
  posibile,
  platit,
  restant,
  imagine,
  pdf,
}: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  useEffect(() => {
    if (d.procesare !== "coada" && d.procesare !== "in_curs") return
    const timer = setInterval(() => {
      router.reload()
    }, 3000)
    return () => clearInterval(timer)
  }, [d.procesare])

  function handleSave(e: React.FormEvent) {
    e.preventDefault()
    post(`/dosar/documente/${d.id}/`)
  }

  return (
    <AppLayout>
      <Head title={`${d.tip_display} ${d.numar} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Documente externe", href: "/dosar/documente/" },
          { label: d.nume_original.slice(0, 40) },
        ]}
        title={`${d.tip_display}${d.numar ? ` ${d.numar}` : ""}`}
        subtitle={`${d.partener || "Partener necompletat"}${d.data_document ? ` · ${fmtDate(d.data_document)}` : ""}`}
        actions={
          <>
            {d.suma !== null ? (
              <StatusBadge
                tone={
                  Number(platit) > 0 && Number(restant) <= 0
                    ? "ok"
                    : Number(platit) > 0
                      ? "warn"
                      : "info"
                }
              >
                {Number(platit) > 0 && Number(restant) <= 0
                  ? "Plătit integral"
                  : Number(platit) > 0
                    ? `Plătit parțial ${fmtMoney(platit)} din ${fmtMoney(d.suma)}`
                    : "Fără plată asociată"}
              </StatusBadge>
            ) : (
              <StatusBadge tone="warn">Incomplet</StatusBadge>
            )}
            <Button variant="outline" asChild>
              <a
                href={`/dosar/documente/${d.id}/fisier/`}
                target="_blank"
                rel="noreferrer"
              >
                <ExternalLink className="size-4" />
                Deschide fișierul
              </a>
            </Button>
          </>
        }
      />

      <div className="space-y-3">
        {(d.procesare === "coada" || d.procesare === "in_curs") && (
          <Alert className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200">
            <Loader2 className="size-4 animate-spin text-blue-600 dark:text-blue-400" />
            <AlertDescription className="text-current">
              <strong>Documentul se citește în fundal</strong> (OCR, partener din ANAF). Datele apar
              în câteva secunde.
            </AlertDescription>
          </Alert>
        )}
        {d.procesare === "eroare" && (
          <Alert variant="destructive">
            <AlertDescription>
              Citirea automată a eșuat ({d.eroare_procesare}). Completează datele manual sau apasă
              „Citește cu OCR”.
            </AlertDescription>
          </Alert>
        )}
        {d.citit_ocr && (
          <Alert className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200">
            <AlertDescription className="space-y-1.5 text-current">
              <div>
                <strong>Date citite prin OCR din imagine.</strong> Verifică{" "}
                <em>suma, data și numărul</em> pe previzualizare înainte să asociezi documentul cu
                o plată.
              </div>
              {d.text_ocr && (
                <details>
                  <summary className="cursor-pointer text-xs underline">Text recunoscut</summary>
                  <pre className="mt-1.5 whitespace-pre-wrap text-xs font-mono">{d.text_ocr}</pre>
                </details>
              )}
            </AlertDescription>
          </Alert>
        )}
        {d.incomplet && (
          <Alert className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
            <AlertDescription className="text-current">
              Datele nu au putut fi citite complet din fișier. Completează <strong>suma</strong> și{" "}
              <strong>data</strong> ca documentul să poată fi potrivit cu o plată.
            </AlertDescription>
          </Alert>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_360px] items-start">
        <div className="space-y-6 min-w-0">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Datele documentului</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSave} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <FormField id="tip" label="Tip" required error={allErrors.tip}>
                    <Select value={data.tip} onValueChange={(v) => setData("tip", v)}>
                      <SelectTrigger id="tip">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {choices.tipuri.map(([k, v]) => (
                          <SelectItem key={k} value={k}>
                            {v}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormField>

                  <FormField id="directie" label="Sens" required error={allErrors.directie}>
                    <Select value={data.directie} onValueChange={(v) => setData("directie", v)}>
                      <SelectTrigger id="directie">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {choices.directii.map(([k, v]) => (
                          <SelectItem key={k} value={k}>
                            {v}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormField>

                  <FormField id="numar" label="Număr document" error={allErrors.numar}>
                    <Input
                      id="numar"
                      value={data.numar}
                      onChange={(e) => setData("numar", e.target.value)}
                    />
                  </FormField>

                  <FormField id="partener" label="Partener" error={allErrors.partener}>
                    <Input
                      id="partener"
                      value={data.partener}
                      onChange={(e) => setData("partener", e.target.value)}
                    />
                  </FormField>

                  <FormField id="cui_partener" label="CUI partener" error={allErrors.cui_partener}>
                    <Input
                      id="cui_partener"
                      value={data.cui_partener}
                      onChange={(e) => setData("cui_partener", e.target.value)}
                    />
                  </FormField>

                  <FormField id="data_document" label="Data documentului" error={allErrors.data_document}>
                    <Input
                      id="data_document"
                      type="date"
                      value={data.data_document}
                      onChange={(e) => setData("data_document", e.target.value)}
                    />
                  </FormField>

                  <FormField id="suma" label="Sumă" error={allErrors.suma}>
                    <Input
                      id="suma"
                      type="text"
                      inputMode="decimal"
                      value={data.suma}
                      onChange={(e) => setData("suma", e.target.value)}
                    />
                  </FormField>

                  <FormField id="moneda" label="Monedă" error={allErrors.moneda}>
                    <Input
                      id="moneda"
                      maxLength={3}
                      value={data.moneda}
                      onChange={(e) => setData("moneda", e.target.value.toUpperCase())}
                    />
                  </FormField>

                  <FormField id="descriere" label="Descriere" error={allErrors.descriere}>
                    <Input
                      id="descriere"
                      value={data.descriere}
                      onChange={(e) => setData("descriere", e.target.value)}
                    />
                  </FormField>
                </div>

                <Button type="submit" disabled={processing}>
                  {processing ? "Se salvează…" : "Salvează"}
                </Button>
              </form>
            </CardContent>
          </Card>

          {alocari.length > 0 && (
            <Card className="overflow-hidden">
              <CardHeader className="border-b py-4">
                <CardTitle className="text-base">Plăți asociate</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableBody>
                    {alocari.map((p) => (
                      <TableRow key={p.id}>
                        <TableCell className="px-5">
                          <Link
                            href={`/banca/tranzactii/${p.tranzactie_id}/`}
                            className="font-semibold text-primary hover:underline"
                          >
                            {fmtDate(p.data)} · {p.banca}
                          </Link>
                          <div className="text-xs text-muted-foreground">
                            {(p.contrapartida || p.descriere).slice(0, 60)}
                          </div>
                        </TableCell>
                        <TableCell className="text-right font-semibold">
                          {fmtMoney(p.suma)}
                        </TableCell>
                        <TableCell className="px-5 text-right">
                          <ConfirmButton
                            label="Desface"
                            title="Desfaci alocarea?"
                            description="Documentul va reveni neasociat acestei plăți."
                            confirmLabel="Desface"
                            variant="outline"
                            size="sm"
                            onConfirm={() =>
                              router.post(`/dosar/documente/alocare/${p.id}/desface/`)
                            }
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}

          {posibile.length > 0 ? (
            <Card className="overflow-hidden">
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
                <CardTitle className="text-base">Plăți care se potrivesc</CardTitle>
                <span className="text-xs text-muted-foreground">
                  Propuneri după sumă, număr, CUI și nume.
                </span>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableBody>
                    {posibile.map((x) => (
                      <TableRow key={x.tranzactie_id}>
                        <TableCell className="px-5">
                          <Link
                            href={`/banca/tranzactii/${x.tranzactie_id}/`}
                            className="font-semibold text-primary hover:underline"
                          >
                            {fmtDate(x.data)} · {fmtMoney(x.suma, x.moneda)}
                          </Link>
                          <div className="text-xs text-muted-foreground">
                            {(x.contrapartida || x.descriere).slice(0, 56)} · {x.banca}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            Scor {x.scor} — {x.motiv}
                          </div>
                        </TableCell>
                        <TableCell className="px-5 text-right">
                          <Button
                            size="sm"
                            onClick={() =>
                              router.post(`/dosar/documente/${d.id}/aloca/`, {
                                tranzactie: x.tranzactie_id,
                              })
                            }
                          >
                            Asociază
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          ) : (
            d.suma !== null &&
            restant !== null &&
            Number(restant) > 0 && (
              <Card>
                <CardContent className="py-5 text-sm text-muted-foreground">
                  Nicio plată din extrase nu se potrivește încă. Importă extrasul lunii sau
                  asociază manual din pagina plății (butonul „Încarcă și alocă” sau selecția de
                  documente).
                </CardContent>
              </Card>
            )
          )}
        </div>

        <aside>
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Previzualizare</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {pdf ? (
                <iframe
                  src={`/dosar/documente/${d.id}/fisier/`}
                  title="Document PDF"
                  className="w-full h-[520px] rounded-md border"
                />
              ) : imagine ? (
                <img
                  src={`/dosar/documente/${d.id}/fisier/`}
                  alt="Document încărcat"
                  className="w-full rounded-md border"
                />
              ) : (
                <p className="text-sm text-muted-foreground">
                  Fișier XML / alt format — deschide-l din butonul de sus.
                </p>
              )}

              {(!pdf || d.incomplet) && (
                <Button
                  type="button"
                  variant="outline"
                  className="w-full"
                  onClick={() => router.post(`/dosar/documente/${d.id}/ocr/`)}
                >
                  <ScanText className="size-4" />
                  Citește cu OCR
                </Button>
              )}

              <ConfirmButton
                label="Șterge documentul"
                title="Ștergi documentul?"
                description="Documentul și fișierul încărcat vor fi șterse definitiv."
                confirmLabel="Șterge"
                destructive
                variant="outline"
                className="w-full"
                onConfirm={() => router.post(`/dosar/documente/${d.id}/sterge/`)}
              />
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
