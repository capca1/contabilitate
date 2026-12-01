import { useRef, useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { FileSpreadsheet, Plus, Search, Upload } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { ConfirmButton } from "@/components/ConfirmButton"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtDateTime, fmtMoney } from "@/lib/format"

interface Props {
  conturi: {
    id: number
    banca_display: string
    denumire: string
    iban: string
    moneda: string
    de_la: string | null
    pana_la: string | null
    nr: number
    nepotrivite: number
    sold_curent: string | null
  }[]
  importuri: {
    id: number
    nume_original: string
    creat_la: string
    cont_banca: string | null
    stare: string
    nr_noi: number
  }[]
  total: number
  nepotrivite: number
  neincasate: number
  propuse: number
}

export default function Acasa({
  conturi,
  importuri,
  total,
  nepotrivite,
  neincasate,
  propuse,
}: Props) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)

  function handleImport(e: React.FormEvent) {
    e.preventDefault()
    if (!file) return
    const fd = new FormData()
    fd.append("fisier", file)
    router.post("/banca/importa/", fd, {
      forceFormData: true,
      onStart: () => setUploading(true),
      onFinish: () => setUploading(false),
    })
  }

  return (
    <AppLayout>
      <Head title="Extrase bancare · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Bani" }, { label: "Extrase bancare" }]}
        title="Extrase bancare"
        subtitle="Conturile firmei, tranzacțiile unificate pe bancă și IBAN, și potrivirea cu documentele."
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href="/banca/extrase-pdf/">Extrase PDF</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href="/banca/reguli/">Reguli</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href="/banca/tranzactii/">Toate tranzacțiile</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href="/banca/conturi/nou/">
                <Plus className="size-4" />
                Cont bancar
              </Link>
            </Button>
          </>
        }
      />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Importă un extras</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          <form onSubmit={handleImport} className="flex flex-wrap items-center gap-3">
            <Input
              ref={fileRef}
              type="file"
              accept=".csv,.xlsx,.xlsm,.txt"
              required
              aria-label="Fișier extras"
              className="max-w-[420px] cursor-pointer"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <Button type="submit" disabled={uploading || !file}>
              <Upload className="size-4" />
              {uploading ? "Se încarcă…" : "Încarcă și mapează"}
            </Button>
          </form>
          <p className="text-xs text-muted-foreground">
            Fișiere editabile .csv sau .xlsx (Revolut Business, ING Business sau altă bancă).
            Același fișier nu se importă de două ori; tranzacțiile suprapuse între extrase se
            ignoră.
          </p>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Tranzacții importate"
          value={total}
          description={`${conturi.length} conturi`}
          href="/banca/tranzactii/"
        />
        <KpiCard
          label="Plăți fără document"
          value={nepotrivite}
          tone={nepotrivite > 0 ? "bad" : "default"}
          description="intră în lipsurile dosarului"
          href="/banca/tranzactii/?stare=nepotrivita&dir=plati"
        />
        <KpiCard
          label="Încasări neasociate"
          value={neincasate}
          description="fără factură emisă"
          href="/banca/tranzactii/?stare=nepotrivita&dir=incasari"
        />
        <KpiCard
          label="Propuneri de potrivire"
          value={propuse}
          tone="accent"
          description="așteaptă confirmarea ta"
          href="/banca/tranzactii/?stare=propuse"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <Card className="overflow-hidden">
          <CardHeader className="border-b py-4">
            <CardTitle className="text-base">Conturi</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="px-5">Bancă</TableHead>
                  <TableHead>IBAN</TableHead>
                  <TableHead>Perioadă</TableHead>
                  <TableHead className="text-right">Tranzacții</TableHead>
                  <TableHead className="text-right">Sold</TableHead>
                  <TableHead className="px-5 text-right"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {conturi.length > 0 ? (
                  conturi.map((c) => (
                    <TableRow key={c.id}>
                      <TableCell className="px-5">
                        <div className="font-semibold">{c.banca_display}</div>
                        {c.denumire && (
                          <div className="text-xs text-muted-foreground">{c.denumire}</div>
                        )}
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs">{c.iban}</span>
                          <StatusBadge tone="mute" dot={false}>
                            {c.moneda}
                          </StatusBadge>
                        </div>
                      </TableCell>
                      <TableCell className="text-sm whitespace-nowrap">
                        {c.de_la ? (
                          `${fmtDate(c.de_la)} – ${fmtDate(c.pana_la)}`
                        ) : (
                          <span className="text-muted-foreground">fără extrase</span>
                        )}
                      </TableCell>
                      <TableCell className="text-right">
                        <div>{c.nr}</div>
                        {c.nepotrivite > 0 && (
                          <div className="text-xs text-destructive">
                            {c.nepotrivite} fără document
                          </div>
                        )}
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        {c.sold_curent !== null ? fmtMoney(c.sold_curent) : "—"}
                      </TableCell>
                      <TableCell className="px-5 text-right">
                        <div className="flex justify-end gap-1.5">
                          <Button variant="outline" size="sm" asChild>
                            <Link href={`/banca/tranzactii/?cont=${c.id}`}>Tranzacții</Link>
                          </Button>
                          <Button variant="outline" size="sm" asChild>
                            <Link href={`/banca/conturi/${c.id}/`}>Editează</Link>
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell colSpan={6} className="px-5 py-8 text-center text-muted-foreground">
                      Niciun cont încă. Încarcă un extras (contul se poate crea la mapare) sau
                      adaugă un cont.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="flex-row items-center justify-between border-b py-4">
              <CardTitle className="text-base">Importuri recente</CardTitle>
              <Link href="/banca/importuri/" className="text-sm text-primary hover:underline">
                Toate →
              </Link>
            </CardHeader>
            <CardContent className="pt-4 space-y-3">
              {importuri.length > 0 ? (
                importuri.map((i) => (
                  <div key={i.id} className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold">{i.nume_original}</div>
                      <div className="text-xs text-muted-foreground">
                        {fmtDateTime(i.creat_la)}
                        {i.cont_banca ? ` · ${i.cont_banca}` : ""}
                      </div>
                    </div>
                    {i.stare === "importat" ? (
                      <StatusBadge tone="ok">{i.nr_noi} noi</StatusBadge>
                    ) : (
                      <Button variant="outline" size="sm" asChild>
                        <Link href={`/banca/import/${i.id}/`}>Continuă</Link>
                      </Button>
                    )}
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">Niciun import încă.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Potrivire cu documentele</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <p className="text-xs text-muted-foreground">
                Caută pentru tranzacțiile nepotrivite documente plătite sau încasate (IBAN
                furnizor, număr factură, sumă, nume).
              </p>
              <Button
                variant="outline"
                className="w-full"
                onClick={() => router.post("/banca/tranzactii/propune/")}
              >
                <Search className="size-4" />
                Caută propuneri
              </Button>
              <ConfirmButton
                label={
                  <>
                    <FileSpreadsheet className="size-4" />
                    Caută și confirmă cele sigure
                  </>
                }
                title="Confirmi automat propunerile sigure?"
                description="Vor fi confirmate automat potrivirile cu scor ≥ 90 (candidat clar)."
                confirmLabel="Confirmă"
                variant="outline"
                className="w-full"
                onConfirm={() =>
                  router.post("/banca/tranzactii/propune/", { confirma_sigure: "1" })
                }
              />
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
