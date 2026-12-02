import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import {
  AlertTriangle,
  Clock,
  FileCheck,
  FileText,
  Paperclip,
  Plus,
  Receipt,
  Search,
  Users,
} from "lucide-react"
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
import { ConfirmButton } from "@/components/ConfirmButton"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge, type StatusTone } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface ContractRow {
  id: number
  directie: string
  directie_display: string
  numar: string
  data_incheiere: string
  data_sfarsit: string | null
  prelungire_automata: boolean
  stare: string
  stare_display: string
  partener: string
  cif: string
  client_id: number | null
  obiect: string
  valoare: string | null
  moneda: string
  periodicitate: string
  periodicitate_display: string
  urmatoarea_facturare: string | null
  zile_expirare: number | null
  expira_curand: boolean
  scadent_facturare: boolean
  has_fisier: boolean
}

interface Props {
  contracte: ContractRow[]
  tab: string
  q: string
  stat: {
    total: number
    active: number
    clienti: number
    furnizori: number
    expira: number
    de_facturat: number
  }
}

const STARE_TONE: Record<string, StatusTone> = {
  activ: "ok",
  ciorna: "mute",
  suspendat: "warn",
  incheiat: "mute",
  reziliat: "bad",
}

export default function ContracteLista({ contracte, tab, q, stat }: Props) {
  const [search, setSearch] = useState(q)

  function applyFilter(nextTab: string, nextQ: string) {
    const params: Record<string, string> = {}
    if (nextTab) params.tab = nextTab
    if (nextQ.trim()) params.q = nextQ.trim()
    router.get("/contracte/", params, { preserveState: true, replace: true })
  }

  return (
    <AppLayout>
      <Head title="Contracte · Contabilitate" />
      <PageHeader
        title="Contracte"
        subtitle="Evidența contractelor cu clienții și furnizorii, acte adiționale și facturare recurentă."
        actions={
          <Button asChild>
            <Link href="/contracte/nou/">
              <Plus className="size-4" />
              Contract nou
            </Link>
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Contracte active"
          value={stat.active}
          icon={FileCheck}
          tone={stat.active > 0 ? "ok" : "default"}
          description={`din ${stat.total} total înregistrate`}
          href="/contracte/"
          active={tab === ""}
        />
        <KpiCard
          label="Clienți / Furnizori"
          value={`${stat.clienti} / ${stat.furnizori}`}
          icon={Users}
          description="vânzări vs. achiziții"
          href="/contracte/?tab=client"
          active={tab === "client" || tab === "furnizor"}
        />
        <KpiCard
          label="Expiră curând"
          value={stat.expira}
          icon={AlertTriangle}
          tone={stat.expira > 0 ? "warn" : "default"}
          description={stat.expira > 0 ? "necesită atenție / prelungire" : "Niciun contract în preaviz"}
          href="/contracte/?tab=expira"
          active={tab === "expira"}
        />
        <KpiCard
          label="De facturat"
          value={stat.de_facturat}
          icon={Clock}
          tone={stat.de_facturat > 0 ? "accent" : "default"}
          description={stat.de_facturat > 0 ? "scadente la emitere factură" : "La zi cu facturarea"}
          href="/contracte/?tab=de_facturat"
          active={tab === "de_facturat"}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={tab || "all"}
          onValueChange={(v) => applyFilter(v === "all" ? "" : v, search)}
        >
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="all">Toate ({stat.total})</TabsTrigger>
            <TabsTrigger value="client">Clienți ({stat.clienti})</TabsTrigger>
            <TabsTrigger value="furnizor">Furnizori ({stat.furnizori})</TabsTrigger>
            <TabsTrigger value="expira">Expiră curând ({stat.expira})</TabsTrigger>
            <TabsTrigger value="de_facturat">De facturat ({stat.de_facturat})</TabsTrigger>
          </TabsList>
        </Tabs>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            applyFilter(tab, search)
          }}
          className="flex items-center gap-2 w-full sm:w-auto"
        >
          <div className="relative flex-1 sm:w-64">
            <Search className="size-4 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Caută număr, partener, obiect…"
              className="pl-8"
            />
          </div>
          <Button type="submit" variant="outline">
            Caută
          </Button>
          {(q || tab) && (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setSearch("")
                applyFilter("", "")
              }}
            >
              Reset
            </Button>
          )}
        </form>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          {contracte.length === 0 ? (
            <div className="py-12 px-6 text-center space-y-3">
              <FileText className="size-10 mx-auto text-muted-foreground/50" />
              <div className="text-sm font-medium">Nu există contracte pentru filtrul selectat.</div>
              <p className="text-xs text-muted-foreground max-w-md mx-auto">
                Adaugă un contract cu un client sau furnizor, atașează documentul semnat și urmărește
                automat scadențele de prelungire și facturare.
              </p>
              <Button asChild size="sm">
                <Link href="/contracte/nou/">
                  <Plus className="size-4" />
                  Adaugă primul contract
                </Link>
              </Button>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Contract</TableHead>
                  <TableHead>Partener</TableHead>
                  <TableHead>Valoare & Periodicitate</TableHead>
                  <TableHead>Valabilitate / Scadență</TableHead>
                  <TableHead>Stare</TableHead>
                  <TableHead className="text-right">Acțiuni</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {contracte.map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="align-top">
                      <div className="flex items-center gap-1.5 font-semibold">
                        <Link
                          href={`/contracte/${c.id}/`}
                          className="text-primary hover:underline"
                        >
                          #{c.numar}
                        </Link>
                        {c.has_fisier && (
                          <span title="Are document atașat">
                            <Paperclip className="size-3.5 text-muted-foreground" />
                          </span>
                        )}
                      </div>
                      <div className="mt-1">
                        <StatusBadge tone={c.directie === "client" ? "info" : "mute"} dot={false}>
                          {c.directie_display}
                        </StatusBadge>
                      </div>
                    </TableCell>

                    <TableCell className="align-top max-w-[260px]">
                      <div className="font-medium truncate">{c.partener}</div>
                      {c.cif && <div className="text-xs text-muted-foreground">{c.cif}</div>}
                      {c.obiect && (
                        <div className="text-xs text-muted-foreground line-clamp-1 mt-0.5">
                          {c.obiect}
                        </div>
                      )}
                    </TableCell>

                    <TableCell className="align-top whitespace-nowrap">
                      <div className="font-medium">
                        {c.valoare ? fmtMoney(c.valoare, c.moneda) : "—"}
                      </div>
                      <div className="text-xs text-muted-foreground">{c.periodicitate_display}</div>
                    </TableCell>

                    <TableCell className="align-top text-xs space-y-1">
                      <div>
                        <span className="text-muted-foreground">Încheiat: </span>
                        {fmtDate(c.data_incheiere)}
                      </div>
                      <div>
                        <span className="text-muted-foreground">Expiră: </span>
                        {c.data_sfarsit ? fmtDate(c.data_sfarsit) : "Nedeterminată"}
                        {c.prelungire_automata && c.data_sfarsit && " (prel. aut.)"}
                      </div>
                      {c.expira_curand && c.zile_expirare !== null && (
                        <div>
                          <StatusBadge tone={c.zile_expirare <= 0 ? "bad" : "warn"}>
                            {c.zile_expirare < 0
                              ? `Expirat de ${Math.abs(c.zile_expirare)} zile`
                              : c.zile_expirare === 0
                                ? "Expiră azi"
                                : `Expiră în ${c.zile_expirare} zile`}
                          </StatusBadge>
                        </div>
                      )}
                      {c.scadent_facturare && c.urmatoarea_facturare && (
                        <div>
                          <StatusBadge tone="info">
                            De facturat ({fmtDate(c.urmatoarea_facturare)})
                          </StatusBadge>
                        </div>
                      )}
                    </TableCell>

                    <TableCell className="align-top">
                      <StatusBadge tone={STARE_TONE[c.stare] ?? "mute"}>
                        {c.stare_display}
                      </StatusBadge>
                    </TableCell>

                    <TableCell className="align-top text-right">
                      <div className="inline-flex items-center justify-end gap-1.5">
                        {c.directie === "client" && c.stare === "activ" && (
                          <ConfirmButton
                            size="sm"
                            variant={c.scadent_facturare ? "default" : "outline"}
                            label={
                              <>
                                <Receipt className="size-3.5" />
                                Factură
                              </>
                            }
                            title={`Generează ciornă de factură din #${c.numar}?`}
                            description="Se va crea o ciornă de factură pe baza liniilor (sau valorii) contractului, pe care o poți verifica înainte de emitere."
                            confirmLabel="Creează ciornă"
                            onConfirm={() =>
                              router.post(`/contracte/${c.id}/genereaza-factura/`, {
                                emite: false,
                              })
                            }
                          />
                        )}
                        <Button variant="ghost" size="sm" asChild>
                          <Link href={`/contracte/${c.id}/`}>Detalii</Link>
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </AppLayout>
  )
}
