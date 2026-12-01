import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Download, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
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
import { FormField } from "@/components/FormField"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { PaginationBar, type PaginationInfo } from "@/components/PaginationBar"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface TranzactieItem {
  id: number
  data: string
  data_efectuarii: string | null
  luna_diferita: boolean
  banca_display: string
  iban_scurt: string
  contrapartida: string
  descriere: string
  suma: string
  moneda: string
  stare: string
  stare_display: string
  nota: string
  nealocat: string
  etichete: { eticheta: string; suma: string; scor: number }[]
  miscari: { persoana_nume: string; categorie_display: string }[]
  first_unconfirmed_id: number | null
}

interface Props {
  items: TranzactieItem[]
  pagination: PaginationInfo
  f: {
    banca: string
    cont: string
    dir: string
    stare: string
    luna: string
    q: string
  }
  tot: { inc: string; pla: string; n: number }
  conturi: { id: string; label: string }[]
  banci: [string, string][]
  luni: string[]
  qs_str: string
}

export default function Tranzactii({
  items,
  pagination,
  f: initialFilters,
  tot,
  conturi,
  banci,
  luni,
  qs_str,
}: Props) {
  const [filters, setFilters] = useState(initialFilters)

  function applyFilters(e: React.FormEvent) {
    e.preventDefault()
    const clean: Record<string, string> = {}
    for (const [k, v] of Object.entries(filters)) {
      if (v) clean[k] = v
    }
    router.get("/banca/tranzactii/", clean)
  }

  function buildPageHref(p: number) {
    const params = new URLSearchParams()
    for (const [k, v] of Object.entries(initialFilters)) {
      if (v) params.set(k, v)
    }
    params.set("p", String(p))
    return `/banca/tranzactii/?${params.toString()}`
  }

  return (
    <AppLayout>
      <Head title="Tranzacții bancare · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Extrase bancare", href: "/banca/" },
          { label: "Tranzacții" },
        ]}
        title="Tranzacții bancare"
        subtitle="Registru unificat pentru toate băncile și IBAN-urile; filtrează pe bancă sau cont."
        actions={
          <>
            <Button variant="outline" asChild>
              <a href={`/banca/tranzactii/export.csv?${qs_str}`}>
                <Download className="size-4" />
                Export CSV
              </a>
            </Button>
            <Button asChild>
              <Link href="/banca/">
                <Plus className="size-4" />
                Importă extras
              </Link>
            </Button>
          </>
        }
      />

      <Card>
        <CardContent className="pt-5">
          <form onSubmit={applyFilters} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6">
              <FormField id="f-banca" label="Bancă">
                <Select
                  value={filters.banca || "__all__"}
                  onValueChange={(v) =>
                    setFilters((prev) => ({ ...prev, banca: v === "__all__" ? "" : v }))
                  }
                >
                  <SelectTrigger id="f-banca">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__all__">Toate</SelectItem>
                    {banci.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="f-cont" label="Cont (IBAN)">
                <Select
                  value={filters.cont || "__all__"}
                  onValueChange={(v) =>
                    setFilters((prev) => ({ ...prev, cont: v === "__all__" ? "" : v }))
                  }
                >
                  <SelectTrigger id="f-cont">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__all__">Toate</SelectItem>
                    {conturi.map((c) => (
                      <SelectItem key={c.id} value={c.id}>
                        {c.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="f-dir" label="Sens">
                <Select
                  value={filters.dir || "__all__"}
                  onValueChange={(v) =>
                    setFilters((prev) => ({ ...prev, dir: v === "__all__" ? "" : v }))
                  }
                >
                  <SelectTrigger id="f-dir">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__all__">Toate</SelectItem>
                    <SelectItem value="plati">Plăți</SelectItem>
                    <SelectItem value="incasari">Încasări</SelectItem>
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="f-stare" label="Stare">
                <Select
                  value={filters.stare || "__all__"}
                  onValueChange={(v) =>
                    setFilters((prev) => ({ ...prev, stare: v === "__all__" ? "" : v }))
                  }
                >
                  <SelectTrigger id="f-stare">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__all__">Toate</SelectItem>
                    <SelectItem value="nepotrivita">Fără document</SelectItem>
                    <SelectItem value="partiala">Parțial alocate</SelectItem>
                    <SelectItem value="asociat">Decontări persoane</SelectItem>
                    <SelectItem value="propuse">Cu propunere</SelectItem>
                    <SelectItem value="potrivita">Potrivite</SelectItem>
                    <SelectItem value="fara_document">Justificate</SelectItem>
                    <SelectItem value="ignorata">Ignorate</SelectItem>
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="f-luna" label="Luna">
                <Select
                  value={filters.luna || "__all__"}
                  onValueChange={(v) =>
                    setFilters((prev) => ({ ...prev, luna: v === "__all__" ? "" : v }))
                  }
                >
                  <SelectTrigger id="f-luna">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__all__">Toate</SelectItem>
                    {luni.map((l) => (
                      <SelectItem key={l} value={l}>
                        {l}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="f-q" label="Caută">
                <Input
                  id="f-q"
                  type="search"
                  value={filters.q}
                  onChange={(e) => setFilters((prev) => ({ ...prev, q: e.target.value }))}
                  placeholder="descriere, partener, IBAN"
                />
              </FormField>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button type="submit">Aplică</Button>
              <Button variant="outline" asChild>
                <Link href="/banca/tranzactii/">Resetează</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-1.5">
        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard
            label="Încasări"
            value={fmtMoney(tot.inc)}
            tone="ok"
            description="pe filtrul curent"
          />
          <KpiCard label="Plăți" value={fmtMoney(tot.pla)} description="pe filtrul curent" />
          <KpiCard
            label="Tranzacții"
            value={tot.n}
            description={`${pagination.numPages} pagini`}
          />
        </div>
        <p className="text-xs text-muted-foreground">
          Totalurile însumează monede diferite dacă nu filtrezi pe un cont.
        </p>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Data</TableHead>
                <TableHead>Cont</TableHead>
                <TableHead>Descriere / contraparte</TableHead>
                <TableHead className="text-right">Sumă</TableHead>
                <TableHead>Document</TableHead>
                <TableHead className="px-5 text-right">Acțiuni</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.length > 0 ? (
                items.map((t) => {
                  const pos = Number(t.suma) > 0
                  const neg = Number(t.suma) < 0
                  const title = (t.contrapartida || t.descriere || "").slice(0, 70)
                  return (
                    <TableRow key={t.id}>
                      <TableCell className="px-5 whitespace-nowrap">
                        <div>{fmtDate(t.data)}</div>
                        {t.luna_diferita && t.data_efectuarii && (
                          <div
                            className="text-xs text-muted-foreground"
                            title="Plata a fost efectuată înainte de decontare; aparține lunii efectuării"
                          >
                            efectuată {fmtDate(t.data_efectuarii)}
                          </div>
                        )}
                      </TableCell>
                      <TableCell>
                        <StatusBadge tone="mute" dot={false}>
                          {t.banca_display}
                        </StatusBadge>
                        <div className="font-mono text-xs text-muted-foreground mt-0.5">
                          {t.iban_scurt}
                        </div>
                      </TableCell>
                      <TableCell className="max-w-[380px]">
                        <Link
                          href={`/banca/tranzactii/${t.id}/`}
                          className="font-semibold text-primary hover:underline line-clamp-1"
                        >
                          {title}
                        </Link>
                        {t.contrapartida && t.descriere && (
                          <div className="text-xs text-muted-foreground line-clamp-1">
                            {t.descriere}
                          </div>
                        )}
                      </TableCell>
                      <TableCell
                        className={`text-right font-semibold whitespace-nowrap ${
                          pos ? "text-emerald-700 dark:text-emerald-400" : ""
                        }`}
                      >
                        {fmtMoney(t.suma, t.moneda)}
                      </TableCell>
                      <TableCell>
                        {t.stare === "potrivita" || t.stare === "partiala" ? (
                          <div className="space-y-1">
                            <StatusBadge tone={t.stare === "potrivita" ? "ok" : "warn"}>
                              {t.stare_display}
                            </StatusBadge>
                            {t.etichete.slice(0, 2).map((p, i) => (
                              <div key={i} className="text-xs text-muted-foreground">
                                {p.eticheta.slice(0, 44)} · {fmtMoney(p.suma)}
                              </div>
                            ))}
                            {t.etichete.length > 2 && (
                              <div className="text-xs text-muted-foreground">
                                + încă {t.etichete.length - 2} documente
                              </div>
                            )}
                            {t.stare === "partiala" && (
                              <div className="text-xs text-destructive">
                                nealocat {fmtMoney(t.nealocat)}
                              </div>
                            )}
                          </div>
                        ) : t.etichete.length > 0 ? (
                          <div className="space-y-1">
                            <StatusBadge tone="info">
                              {t.etichete.length > 1
                                ? `Combinație de ${t.etichete.length} documente`
                                : `Propunere ${t.etichete[0].scor}`}
                            </StatusBadge>
                            {t.etichete.slice(0, 2).map((p, i) => (
                              <div key={i} className="text-xs text-muted-foreground">
                                {p.eticheta.slice(0, 46)}
                              </div>
                            ))}
                          </div>
                        ) : t.stare === "asociat" ? (
                          <div className="space-y-1">
                            <StatusBadge tone="info">Decontare persoană</StatusBadge>
                            {t.miscari.map((m, i) => (
                              <div key={i} className="text-xs text-muted-foreground">
                                {m.persoana_nume} · {m.categorie_display}
                              </div>
                            ))}
                          </div>
                        ) : t.stare === "fara_document" ? (
                          <div>
                            <StatusBadge tone="mute">Justificat</StatusBadge>
                            {t.nota && (
                              <div className="text-xs text-muted-foreground mt-0.5">{t.nota}</div>
                            )}
                          </div>
                        ) : t.stare === "ignorata" ? (
                          <div>
                            <StatusBadge tone="mute">Ignorată</StatusBadge>
                            {t.nota && (
                              <div className="text-xs text-muted-foreground mt-0.5">{t.nota}</div>
                            )}
                          </div>
                        ) : (
                          <StatusBadge tone={neg ? "bad" : "warn"}>Fără document</StatusBadge>
                        )}
                      </TableCell>
                      <TableCell className="px-5 text-right">
                        <div className="flex justify-end gap-1.5">
                          {t.first_unconfirmed_id && (
                            <Button
                              size="sm"
                              onClick={() =>
                                router.post(
                                  `/banca/potriviri/${t.first_unconfirmed_id}/confirma/`,
                                  { next: `/banca/tranzactii/?${qs_str}` }
                                )
                              }
                            >
                              Confirmă
                            </Button>
                          )}
                          <Button variant="outline" size="sm" asChild>
                            <Link href={`/banca/tranzactii/${t.id}/`}>Detalii</Link>
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  )
                })
              ) : (
                <TableRow>
                  <TableCell colSpan={6} className="px-5 py-8 text-center text-muted-foreground">
                    Nicio tranzacție pentru filtrul ales.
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
