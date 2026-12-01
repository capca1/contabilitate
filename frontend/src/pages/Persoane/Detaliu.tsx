import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Download } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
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
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface Props {
  p: { id: number; nume: string; roluri: string }
  solduri: {
    cod: string
    eticheta: string
    sold: string
    cont: string
    nr: number
    descriere: string
  }[]
  total: string
  cat: string
  registru: {
    id: number
    data: string
    categorie_display: string
    descriere: string
    suma: string
    sold: string
    tranzactie_id: number | null
    tranzactie_banca: string | null
  }[]
  propuneri: {
    t_id: number
    data: string
    contrapartida: string
    descriere: string
    referinta: string
    banca: string
    suma: string
    motiv: string
    categorie: string
  }[]
  categorii: [string, string][]
  miscareInitial: {
    data: string
    categorie: string
    sens: string
    suma: string
    descriere: string
  }
  sensuri: [string, string][]
}

export default function Detaliu({
  p,
  solduri,
  total,
  cat,
  registru,
  propuneri,
  categorii,
  miscareInitial,
  sensuri,
}: Props) {
  const [selectedProp, setSelectedProp] = useState<Record<number, boolean>>(() =>
    Object.fromEntries(propuneri.map((x) => [x.t_id, true]))
  )
  const [propCats, setPropCats] = useState<Record<number, string>>(() =>
    Object.fromEntries(propuneri.map((x) => [x.t_id, x.categorie]))
  )
  const [miscare, setMiscare] = useState(miscareInitial)

  const totalNum = Number(total)
  const activeCatLabel = solduri.find((c) => c.cod === cat)?.eticheta

  function submitPropuneri(e: React.FormEvent) {
    e.preventDefault()
    const ids = propuneri.filter((x) => selectedProp[x.t_id]).map((x) => String(x.t_id))
    const payload: Record<string, unknown> = { t: ids }
    for (const x of propuneri) {
      payload[`cat_${x.t_id}`] = propCats[x.t_id] || x.categorie
    }
    router.post(`/persoane/${p.id}/propuneri/`, payload as Record<string, never>)
  }

  function submitMiscare(e: React.FormEvent) {
    e.preventDefault()
    router.post(`/persoane/${p.id}/miscare/`, miscare, {
      onSuccess: () =>
        setMiscare((prev) => ({ ...prev, suma: "", descriere: "" })),
    })
  }

  return (
    <AppLayout>
      <Head title={`${p.nume} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Decontări persoane", href: "/persoane/" },
          { label: p.nume },
        ]}
        title={p.nume}
        subtitle={`${p.roluri} · + = firma datorează persoanei · − = persoana datorează firmei`}
        actions={
          <>
            <StatusBadge
              tone={totalNum > 0 ? "warn" : totalNum < 0 ? "bad" : "ok"}
              className="h-8 px-3 text-sm"
            >
              Sold net {fmtMoney(total, "RON")}
            </StatusBadge>
            <Button variant="outline" asChild>
              <a href={`/persoane/${p.id}/export.csv`}>
                <Download className="size-4" />
                Export CSV
              </a>
            </Button>
            <Button variant="outline" asChild>
              <Link href={`/persoane/${p.id}/edit/`}>Editează</Link>
            </Button>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {solduri.map((c) => {
          const val = Number(c.sold)
          return (
            <KpiCard
              key={c.cod}
              label={c.eticheta}
              value={fmtMoney(c.sold)}
              tone={val < 0 ? "bad" : "default"}
              active={cat === c.cod}
              href={`/persoane/${p.id}/?categorie=${c.cod}`}
              description={`${c.cont} · ${c.nr} mișcări${val < 0 && c.cod === "avans_decontare" ? " · de justificat" : ""}`}
            />
          )
        })}
      </div>

      {propuneri.length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
            <CardTitle className="text-base">
              Din extrase — așteaptă alocarea ({propuneri.length})
            </CardTitle>
            <span className="text-xs text-muted-foreground">
              Categoria e doar o propunere din descriere; o poți schimba.
            </span>
          </CardHeader>
          <form onSubmit={submitPropuneri}>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-10 px-4"></TableHead>
                    <TableHead>Data</TableHead>
                    <TableHead>Tranzacție</TableHead>
                    <TableHead className="text-right">Sumă</TableHead>
                    <TableHead className="px-4">Categorie</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {propuneri.map((x) => (
                    <TableRow key={x.t_id}>
                      <TableCell className="px-4">
                        <Checkbox
                          checked={!!selectedProp[x.t_id]}
                          onCheckedChange={(c) =>
                            setSelectedProp((prev) => ({ ...prev, [x.t_id]: c === true }))
                          }
                          aria-label="Alege tranzacția"
                        />
                      </TableCell>
                      <TableCell className="whitespace-nowrap">{fmtDate(x.data)}</TableCell>
                      <TableCell>
                        <Link
                          href={`/banca/tranzactii/${x.t_id}/`}
                          className="font-semibold text-primary hover:underline"
                        >
                          {(x.contrapartida || x.descriere).slice(0, 48)}
                        </Link>
                        <div className="text-xs text-muted-foreground">
                          {(x.referinta || x.descriere).slice(0, 70)} · {x.banca}
                        </div>
                        <div className="text-xs text-muted-foreground">{x.motiv}</div>
                      </TableCell>
                      <TableCell
                        className={`text-right font-semibold whitespace-nowrap ${
                          Number(x.suma) > 0 ? "text-emerald-700 dark:text-emerald-400" : ""
                        }`}
                      >
                        {fmtMoney(x.suma)}
                      </TableCell>
                      <TableCell className="px-4">
                        <Select
                          value={propCats[x.t_id] || x.categorie}
                          onValueChange={(v) =>
                            setPropCats((prev) => ({ ...prev, [x.t_id]: v }))
                          }
                        >
                          <SelectTrigger className="w-[210px] h-8" aria-label="Categorie">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {categorii.map(([cod, et]) => (
                              <SelectItem key={cod} value={cod}>
                                {et}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
            <div className="flex flex-wrap items-center gap-3 border-t p-4">
              <Button type="submit">Alocă tranzacțiile bifate</Button>
              <span className="text-xs text-muted-foreground">
                Se alocă integral, pe categoria aleasă pe rând.
              </span>
            </div>
          </form>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <Card className="overflow-hidden">
          <CardHeader className="flex-row items-center justify-between border-b py-4">
            <CardTitle className="text-base">
              Registru{activeCatLabel ? ` — ${activeCatLabel}` : ""}
            </CardTitle>
            {cat && (
              <Link href={`/persoane/${p.id}/`} className="text-sm text-primary hover:underline">
                Toate categoriile →
              </Link>
            )}
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="px-5">Data</TableHead>
                  <TableHead>Categorie</TableHead>
                  <TableHead>Descriere</TableHead>
                  <TableHead className="text-right">Sumă</TableHead>
                  <TableHead className="text-right">Sold curent</TableHead>
                  <TableHead className="px-5 text-right"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {registru.length > 0 ? (
                  registru.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell className="px-5 whitespace-nowrap">
                        {fmtDate(r.data)}
                      </TableCell>
                      <TableCell>
                        <StatusBadge tone="mute">{r.categorie_display}</StatusBadge>
                      </TableCell>
                      <TableCell>
                        <div>{r.descriere.slice(0, 70)}</div>
                        {r.tranzactie_id && (
                          <div className="text-xs text-muted-foreground">
                            <Link
                              href={`/banca/tranzactii/${r.tranzactie_id}/`}
                              className="text-primary hover:underline"
                            >
                              din extras · {r.tranzactie_banca}
                            </Link>
                          </div>
                        )}
                      </TableCell>
                      <TableCell
                        className={`text-right font-semibold whitespace-nowrap ${
                          Number(r.suma) > 0 ? "text-emerald-700 dark:text-emerald-400" : ""
                        }`}
                      >
                        {fmtMoney(r.suma)}
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        {fmtMoney(r.sold)}
                      </TableCell>
                      <TableCell className="px-5 text-right">
                        {!r.tranzactie_id && (
                          <ConfirmButton
                            label="Șterge"
                            title="Ștergi mișcarea?"
                            description="Mișcarea manuală va fi ștearsă din registru."
                            confirmLabel="Șterge"
                            destructive
                            variant="outline"
                            size="sm"
                            onConfirm={() =>
                              router.post(`/persoane/miscare/${r.id}/sterge/`)
                            }
                          />
                        )}
                      </TableCell>
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell colSpan={6} className="px-5 py-8 text-center text-muted-foreground">
                      Nicio mișcare încă.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Adaugă o mișcare manuală</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-muted-foreground">
                Pentru ce nu vine din extras: salariu net datorat (statul de plată), decont de
                cheltuieli care justifică un avans, dividende datorate.
              </p>
              <form onSubmit={submitMiscare} className="space-y-3">
                <FormField id="m-data" label="Data" required>
                  <Input
                    id="m-data"
                    type="date"
                    value={miscare.data}
                    onChange={(e) => setMiscare((prev) => ({ ...prev, data: e.target.value }))}
                    required
                  />
                </FormField>
                <FormField id="m-cat" label="Categorie" required>
                  <Select
                    value={miscare.categorie}
                    onValueChange={(v) => setMiscare((prev) => ({ ...prev, categorie: v }))}
                  >
                    <SelectTrigger id="m-cat">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {categorii.map(([cod, et]) => (
                        <SelectItem key={cod} value={cod}>
                          {et}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
                <FormField id="m-sens" label="Efect pe sold" required>
                  <Select
                    value={miscare.sens}
                    onValueChange={(v) => setMiscare((prev) => ({ ...prev, sens: v }))}
                  >
                    <SelectTrigger id="m-sens">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {sensuri.map(([cod, et]) => (
                        <SelectItem key={cod} value={cod}>
                          {et}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
                <FormField id="m-suma" label="Sumă" required>
                  <Input
                    id="m-suma"
                    type="text"
                    inputMode="decimal"
                    value={miscare.suma}
                    onChange={(e) => setMiscare((prev) => ({ ...prev, suma: e.target.value }))}
                    required
                  />
                </FormField>
                <FormField
                  id="m-desc"
                  label="Descriere"
                  hint='Ex. „Salariu net septembrie 2026”, „Decont cheltuieli — bon carburant”.'
                >
                  <Input
                    id="m-desc"
                    value={miscare.descriere}
                    onChange={(e) =>
                      setMiscare((prev) => ({ ...prev, descriere: e.target.value }))
                    }
                  />
                </FormField>
                <Button type="submit" className="w-full">
                  Adaugă
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Cum se citește soldul</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {solduri.map((c) => (
                <div key={c.cod}>
                  <div>
                    <strong className="text-sm">{c.eticheta}</strong>{" "}
                    <span className="text-muted-foreground">({c.cont})</span>
                  </div>
                  <div className="text-muted-foreground">{c.descriere}</div>
                </div>
              ))}
              <p className="text-muted-foreground pt-1">
                Conturile sunt orientative; confirmă încadrarea cu contabilul.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
