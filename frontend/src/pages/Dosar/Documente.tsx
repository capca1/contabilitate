import { useEffect, useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Loader2, Upload } from "lucide-react"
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { PaginationBar, type PaginationInfo } from "@/components/PaginationBar"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { compressImageIfNeeded, fmtDate, fmtMoney } from "@/lib/format"

interface DocItem {
  id: number
  procesare: string
  data_document: string | null
  tip_display: string
  numar: string
  nume_original: string
  directie: string
  citit_ocr: boolean
  partener: string
  cui_partener: string
  suma: string | null
  moneda: string
  platit: string
  restant: string | null
}

interface Props {
  items: DocItem[]
  pagination: PaginationInfo
  f: { stare: string; q: string; directie: string }
  stat: { total: number; incomplete: number; fara_plata: number }
  in_lucru: number
}

export default function Documente({
  items,
  pagination,
  f: initialFilters,
  stat,
  in_lucru,
}: Props) {
  const [files, setFiles] = useState<FileList | null>(null)
  const [directieUpload, setDirectieUpload] = useState("primit")
  const [uploadState, setUploadState] = useState<"" | "prep" | "up">("")
  const [filters, setFilters] = useState(initialFilters)

  useEffect(() => {
    if (in_lucru <= 0) return
    const timer = setInterval(() => {
      router.reload({
        only: ["items", "stat", "in_lucru", "pagination", "navCounts"],
      })
    }, 3500)
    return () => clearInterval(timer)
  }, [in_lucru])

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault()
    if (!files || files.length === 0) return
    setUploadState("prep")
    const processed = await Promise.all(Array.from(files).map(compressImageIfNeeded))
    setUploadState("up")
    const fd = new FormData()
    for (const f of processed) {
      fd.append("fisiere", f, f.name)
    }
    fd.append("directie", directieUpload)
    router.post("/dosar/documente/incarca/", fd, {
      forceFormData: true,
      onFinish: () => {
        setUploadState("")
        setFiles(null)
      },
    })
  }

  function applyFilters(e: React.FormEvent) {
    e.preventDefault()
    const clean: Record<string, string> = {}
    for (const [k, v] of Object.entries(filters)) {
      if (v) clean[k] = v
    }
    router.get("/dosar/documente/", clean)
  }

  function buildPageHref(p: number) {
    const params = new URLSearchParams()
    if (initialFilters.stare) params.set("stare", initialFilters.stare)
    if (initialFilters.q) params.set("q", initialFilters.q)
    if (initialFilters.directie) params.set("directie", initialFilters.directie)
    params.set("p", String(p))
    return `/dosar/documente/?${params.toString()}`
  }

  return (
    <AppLayout>
      <Head title="Documente externe · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Documente" }, { label: "Documente externe" }]}
        title="Documente externe"
        subtitle="Bonuri, facturi și chitanțe din surse care nu sunt în ANAF. Se potrivesc cu plățile din extrase."
      />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Încarcă documente</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-3">
            <Input
              type="file"
              multiple
              accept=".pdf,.jpg,.jpeg,.png,.webp,.xml"
              required
              aria-label="Fișiere"
              className="flex-1 min-w-[260px] max-w-[420px] cursor-pointer"
              onChange={(e) => setFiles(e.target.files)}
            />
            <Select value={directieUpload} onValueChange={setDirectieUpload}>
              <SelectTrigger className="w-[220px]" aria-label="Tip">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="primit">Primite (cheltuieli)</SelectItem>
                <SelectItem value="emis">Emise de noi (încasări)</SelectItem>
              </SelectContent>
            </Select>
            <Button
              type="submit"
              disabled={!files || files.length === 0 || uploadState !== ""}
            >
              <Upload className="size-4" />
              {uploadState === "prep"
                ? "Se pregătesc fișierele…"
                : uploadState === "up"
                  ? "Se încarcă…"
                  : "Încarcă"}
            </Button>
          </form>
          <p className="text-xs text-muted-foreground">
            PDF cu text și XML (e-Factura) se citesc automat: număr, dată, sumă, CUI, IBAN, partener
            (din registrul ANAF). Pozele și scanările se încarcă „incomplete” — completezi suma și
            data. Fișiere de până la 15 MB; același fișier nu se încarcă de două ori.
          </p>
        </CardContent>
      </Card>

      {in_lucru > 0 && (
        <Alert className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200">
          <Loader2 className="size-4 animate-spin text-blue-600 dark:text-blue-400" />
          <AlertDescription className="text-current">
            <strong>{in_lucru} documente se citesc în fundal</strong> (OCR, partener din ANAF).
            Pagina se actualizează singură.
          </AlertDescription>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Documente" value={stat.total} description="încărcate" href="/dosar/documente/" />
        <KpiCard
          label="Incomplete"
          value={stat.incomplete}
          tone={stat.incomplete > 0 ? "warn" : "default"}
          description="lipsesc suma sau data"
          href="/dosar/documente/?stare=incomplete"
        />
        <KpiCard
          label="Fără plată asociată"
          value={stat.fara_plata}
          tone={stat.fara_plata > 0 ? "accent" : "default"}
          description="nu au legătură cu un extras"
          href="/dosar/documente/?stare=fara_plata"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <form onSubmit={applyFilters} className="flex flex-wrap flex-1 items-center gap-2">
          <Input
            type="search"
            value={filters.q}
            onChange={(e) => setFilters((prev) => ({ ...prev, q: e.target.value }))}
            placeholder="Partener, număr sau CUI"
            aria-label="Căutare"
            className="flex-1 min-w-[220px] bg-card"
          />
          <Select
            value={filters.stare || "__all__"}
            onValueChange={(v) =>
              setFilters((prev) => ({ ...prev, stare: v === "__all__" ? "" : v }))
            }
          >
            <SelectTrigger className="w-[180px] bg-card" aria-label="Stare">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">Toate</SelectItem>
              <SelectItem value="incomplete">Incomplete</SelectItem>
              <SelectItem value="fara_plata">Fără plată</SelectItem>
              <SelectItem value="cu_plata">Cu plată asociată</SelectItem>
            </SelectContent>
          </Select>
          <Select
            value={filters.directie || "__all__"}
            onValueChange={(v) =>
              setFilters((prev) => ({ ...prev, directie: v === "__all__" ? "" : v }))
            }
          >
            <SelectTrigger className="w-[170px] bg-card" aria-label="Sens">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">Primite și emise</SelectItem>
              <SelectItem value="primit">Primite</SelectItem>
              <SelectItem value="emis">Emise</SelectItem>
            </SelectContent>
          </Select>
          <Button type="submit" variant="outline">
            Filtrează
          </Button>
        </form>

        {stat.incomplete > 0 && (
          <Button
            type="button"
            variant="outline"
            onClick={() => router.post("/dosar/documente/ocr/")}
          >
            Citește cu OCR documentele incomplete ({stat.incomplete})
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Data</TableHead>
                <TableHead>Document</TableHead>
                <TableHead>Partener</TableHead>
                <TableHead className="text-right">Sumă</TableHead>
                <TableHead className="px-5">Plată</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.length > 0 ? (
                items.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="px-5 whitespace-nowrap">
                      {d.procesare === "coada" || d.procesare === "in_curs" ? (
                        <StatusBadge tone="info">se citește…</StatusBadge>
                      ) : d.data_document ? (
                        fmtDate(d.data_document)
                      ) : (
                        <StatusBadge tone="warn">fără dată</StatusBadge>
                      )}
                    </TableCell>
                    <TableCell>
                      <Link
                        href={`/dosar/documente/${d.id}/`}
                        className="font-semibold text-primary hover:underline"
                      >
                        {d.tip_display}
                        {d.numar ? ` ${d.numar}` : ""}
                      </Link>
                      <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground mt-0.5">
                        <span>{d.nume_original.slice(0, 42)}</span>
                        {d.directie === "emis" && <span>· emis</span>}
                        {d.citit_ocr && <StatusBadge tone="mute">OCR</StatusBadge>}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div>{d.partener || "—"}</div>
                      {d.cui_partener && (
                        <div className="text-xs text-muted-foreground">CUI {d.cui_partener}</div>
                      )}
                    </TableCell>
                    <TableCell className="text-right font-semibold whitespace-nowrap">
                      {d.suma !== null ? (
                        fmtMoney(d.suma, d.moneda)
                      ) : (
                        <StatusBadge tone="warn">fără sumă</StatusBadge>
                      )}
                    </TableCell>
                    <TableCell className="px-5">
                      {d.suma === null ? (
                        <StatusBadge tone="mute">completează datele</StatusBadge>
                      ) : Number(d.platit) > 0 && Number(d.restant) <= 0 ? (
                        <StatusBadge tone="ok">Plătit integral</StatusBadge>
                      ) : Number(d.platit) > 0 ? (
                        <StatusBadge tone="warn">
                          Parțial: {fmtMoney(d.platit)} din {fmtMoney(d.suma)}
                        </StatusBadge>
                      ) : (
                        <StatusBadge tone="info">Fără plată asociată</StatusBadge>
                      )}
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={5} className="px-5 py-8 text-center text-muted-foreground">
                    Niciun document pentru filtrul ales.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <PaginationBar pagination={pagination} buildHref={buildPageHref} />
    </AppLayout>
  )
}
