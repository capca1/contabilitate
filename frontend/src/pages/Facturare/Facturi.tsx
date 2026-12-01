import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Plus, Search } from "lucide-react"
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
import { AnafChip, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface FacturaRow {
  id: number
  numar_complet: string
  tip: string
  mediu_trimitere: string
  data_emitere: string
  client_denumire: string
  client_cif_tva: string
  emisa: boolean
  total: string
  moneda: string
  stare_anaf: string
  id_incarcare: string
  retrimitere_posibila: boolean
}

interface Props {
  facturi: FacturaRow[]
  stare: string
  q: string
  nr: Record<string, number>
  total: number
}

export default function Facturi({ facturi, stare, q: initialQ, nr, total }: Props) {
  const [q, setQ] = useState(initialQ)

  function navigateTab(val: string) {
    const params: Record<string, string> = {}
    if (val && val !== "toate") params.stare = val
    if (q) params.q = q
    router.get("/facturi/", params)
  }

  function handleSearch(e: React.FormEvent) {
    e.preventDefault()
    const params: Record<string, string> = {}
    if (stare) params.stare = stare
    if (q) params.q = q
    router.get("/facturi/", params)
  }

  const tabs = [
    { key: "toate", label: "Toate", count: total },
    { key: "ciorna", label: "Ciorne", count: nr.ciorna || 0 },
    { key: "netrimisa", label: "De trimis", count: nr.netrimisa || 0 },
    { key: "in_prelucrare", label: "În prelucrare", count: nr.in_prelucrare || 0 },
    { key: "ok", label: "Validate", count: nr.ok || 0 },
    { key: "nok", label: "Respinse", count: nr.nok || 0 },
  ]

  return (
    <AppLayout>
      <Head title="Facturi emise · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Facturare" }, { label: "Facturi emise" }]}
        title="Facturi emise"
        actions={
          <Button asChild>
            <Link href="/facturi/noua/">
              <Plus className="size-4" />
              Factură nouă
            </Link>
          </Button>
        }
      />

      <Tabs value={stare || "toate"} onValueChange={navigateTab}>
        <TabsList className="flex-wrap h-auto">
          {tabs.map((t) => (
            <TabsTrigger key={t.key} value={t.key} className="gap-1.5">
              {t.label}
              <Badge variant="secondary" className="rounded-full px-1.5 py-0 text-[11px]">
                {t.count}
              </Badge>
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Caută după client, CUI sau număr"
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
                <TableHead className="px-5">Număr</TableHead>
                <TableHead>Data</TableHead>
                <TableHead>Client</TableHead>
                <TableHead className="text-right">Total</TableHead>
                <TableHead>ANAF</TableHead>
                <TableHead className="px-5 text-right">Acțiuni</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {facturi.length > 0 ? (
                facturi.map((f) => (
                  <TableRow key={f.id}>
                    <TableCell className="px-5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Link
                          href={f.emisa ? `/facturi/${f.id}/` : `/facturi/${f.id}/edit/`}
                          className="font-semibold text-primary hover:underline"
                        >
                          {f.numar_complet}
                        </Link>
                        {f.tip === "381" && <StatusBadge tone="mute">storno</StatusBadge>}
                        {f.mediu_trimitere === "test" && (
                          <StatusBadge tone="mute">mediu test</StatusBadge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {fmtDate(f.data_emitere)}
                    </TableCell>
                    <TableCell>
                      <div>{f.client_denumire}</div>
                      {f.client_cif_tva && (
                        <div className="text-xs text-muted-foreground">{f.client_cif_tva}</div>
                      )}
                    </TableCell>
                    <TableCell className="text-right font-semibold whitespace-nowrap">
                      {f.emisa ? fmtMoney(f.total, f.moneda) : "—"}
                    </TableCell>
                    <TableCell>
                      <AnafChip emisa={f.emisa} stare_anaf={f.stare_anaf} />
                      {f.id_incarcare && (
                        <div className="text-xs text-muted-foreground mt-0.5">
                          index {f.id_incarcare}
                        </div>
                      )}
                    </TableCell>
                    <TableCell className="px-5 text-right">
                      <div className="flex justify-end gap-1.5">
                        {f.emisa && (
                          <Button variant="outline" size="sm" asChild>
                            <a href={`/facturi/${f.id}/pdf/`} target="_blank" rel="noreferrer">
                              PDF
                            </a>
                          </Button>
                        )}
                        {f.retrimitere_posibila && (
                          <Button size="sm" asChild>
                            <Link href={`/facturi/${f.id}/`}>Trimite</Link>
                          </Button>
                        )}
                        {!f.emisa && (
                          <Button variant="outline" size="sm" asChild>
                            <Link href={`/facturi/${f.id}/edit/`}>Continuă</Link>
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={6} className="px-5 py-8 text-center text-muted-foreground">
                    Nicio factură pentru filtrul ales.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <p className="text-xs text-muted-foreground">
        Facturile validate la ANAF nu se șterg: se corectează cu notă de credit (storno).
      </p>
    </AppLayout>
  )
}
