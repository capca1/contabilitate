import { useState } from "react"
import { Head, Link, router, usePage } from "@inertiajs/react"
import { AlertCircle, Download, RefreshCw, Search } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/PageHeader"
import { PaginationBar, type PaginationInfo } from "@/components/PaginationBar"
import { mapDjangoBadgeTone, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"
import type { SharedPageProps } from "@/types/inertia"

interface SpvItem {
  id: number
  data: string | null
  partener: string
  numar_factura: string
  valoare_totala: string | null
  moneda: string
  stare: string
  stare_display: string
  data_scadenta: string | null
  stare_plata: [string, string] | null
  iban_furnizor: string
}

interface Props {
  items: SpvItem[]
  pagination: PaginationInfo
  dir: string
  q: string
  stat: {
    nedescarcate: number
    erori: number
    de_platit: number
  }
}

export default function Documente({ items, pagination, dir, q: initialQ, stat }: Props) {
  const { firma } = usePage<SharedPageProps>().props
  const [q, setQ] = useState(initialQ)
  const [syncing, setSyncing] = useState(false)

  function navigateTab(newDir: string) {
    router.get("/anaf/documente/", { dir: newDir, ...(q ? { q } : {}) })
  }

  function handleSearch(e: React.FormEvent) {
    e.preventDefault()
    router.get("/anaf/documente/", { dir, ...(q ? { q } : {}) })
  }

  function buildPageHref(p: number) {
    const params = new URLSearchParams({ dir, p: String(p) })
    if (q) params.set("q", q)
    return `/anaf/documente/?${params.toString()}`
  }

  function sync(lista: string) {
    router.post(
      "/anaf/documente/sincronizeaza/",
      { lista },
      {
        onStart: () => setSyncing(true),
        onFinish: () => setSyncing(false),
      }
    )
  }

  const showPaymentCols = dir === "primite" || dir === "de_platit"

  return (
    <AppLayout>
      <Head title="Documente ANAF · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Documente" }, { label: "Documente ANAF" }]}
        title="Documente ANAF"
        subtitle={`Arhivă locală a mesajelor din SPV (facturi primite și trimise) · ${firma?.denumire ?? ""}`}
        actions={
          <>
            {stat.nedescarcate > 0 && (
              <Button variant="outline" disabled={syncing} onClick={() => sync("0")}>
                <Download className="size-4" />
                Descarcă următoarele ({stat.nedescarcate})
              </Button>
            )}
            <Button disabled={syncing} onClick={() => sync("1")}>
              <RefreshCw className={`size-4 ${syncing ? "animate-spin" : ""}`} />
              Sincronizează cu ANAF
            </Button>
          </>
        }
      />

      <Alert className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
        <AlertCircle className="size-4 text-amber-600 dark:text-amber-400" />
        <AlertDescription className="flex flex-wrap items-center gap-2 text-current">
          <span>
            ANAF păstrează mesajele doar <strong>60 de zile</strong>. Aplicația le arhivează automat
            în fiecare zi (07:30); sincronizarea manuală e doar pentru urgențe.
          </span>
          {stat.erori > 0 && <StatusBadge tone="bad">{stat.erori} cu erori</StatusBadge>}
        </AlertDescription>
      </Alert>

      <Tabs value={dir} onValueChange={navigateTab}>
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="primite">Primite (furnizori)</TabsTrigger>
          <TabsTrigger value="de_platit" className="gap-1.5">
            De plătit
            <Badge variant="secondary" className="rounded-full px-1.5 py-0 text-[11px]">
              {stat.de_platit}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="trimise">Trimise</TabsTrigger>
          <TabsTrigger value="erori">Erori și mesaje</TabsTrigger>
        </TabsList>
      </Tabs>

      <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Furnizor, număr sau CUI"
            aria-label="Căutare"
            className="pl-9 bg-card"
          />
        </div>
        <Button type="submit" variant="outline">
          Caută
        </Button>
      </form>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Data</TableHead>
                <TableHead>{dir === "trimise" ? "Client" : "Furnizor"}</TableHead>
                <TableHead>Număr</TableHead>
                <TableHead className="text-right">Total</TableHead>
                {showPaymentCols && (
                  <>
                    <TableHead>Scadență / plată</TableHead>
                    <TableHead>IBAN</TableHead>
                  </>
                )}
                <TableHead className="px-5">Stare</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.length > 0 ? (
                items.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="px-5 whitespace-nowrap">{fmtDate(d.data)}</TableCell>
                    <TableCell>{d.partener}</TableCell>
                    <TableCell>
                      <Link
                        href={`/anaf/documente/${d.id}/`}
                        className="font-semibold text-primary hover:underline"
                      >
                        {d.numar_factura || "(nedescărcat)"}
                      </Link>
                    </TableCell>
                    <TableCell className="text-right font-medium whitespace-nowrap">
                      {d.valoare_totala !== null ? fmtMoney(d.valoare_totala, d.moneda) : ""}
                    </TableCell>
                    {showPaymentCols && (
                      <>
                        <TableCell>
                          {d.stare === "parsat" && (
                            <div className="space-y-1">
                              {d.data_scadenta && (
                                <div className="text-xs">{fmtDate(d.data_scadenta)}</div>
                              )}
                              {d.stare_plata && (
                                <StatusBadge tone={mapDjangoBadgeTone(d.stare_plata[0])}>
                                  {d.stare_plata[1]}
                                </StatusBadge>
                              )}
                            </div>
                          )}
                        </TableCell>
                        <TableCell className="font-mono text-xs">{d.iban_furnizor}</TableCell>
                      </>
                    )}
                    <TableCell className="px-5">
                      <StatusBadge
                        tone={
                          d.stare === "parsat" ? "ok" : d.stare === "eroare" ? "bad" : "mute"
                        }
                      >
                        {d.stare_display}
                      </StatusBadge>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell
                    colSpan={showPaymentCols ? 7 : 5}
                    className="px-5 py-8 text-center text-muted-foreground"
                  >
                    Niciun document. Apasă „Sincronizează cu ANAF”.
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
