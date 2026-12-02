import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Plus, Trash2, Upload } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { Textarea } from "@/components/ui/textarea"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"
import { compressImageIfNeeded, fmtMoney, parseNumber } from "@/lib/format"

interface LineItem {
  id: number | null
  denumire: string
  um: string
  cantitate: string
  pret_unitar: string
  cota_tva: string
  DELETE?: boolean
}

interface ContractFormInitial {
  directie: string
  numar: string
  data_incheiere: string
  data_inceput: string
  data_sfarsit: string
  prelungire_automata: boolean
  zile_preaviz: string
  stare: string
  client: string
  partener_nume: string
  partener_cif: string
  obiect: string
  valoare: string
  moneda: string
  periodicitate: string
  zi_facturare: string
  termen_plata_zile: string
  urmatoarea_facturare: string
  observatii: string
}

interface Props {
  contract: {
    id: number
    numar: string
    nume_fisier: string
    has_fisier: boolean
  } | null
  initial: ContractFormInitial
  initialLines: LineItem[]
  errors: Record<string, string>
  lineErrors: Record<string, string>[]
  choices: {
    directii: [string, string][]
    stari: [string, string][]
    periodicitati: [string, string][]
    monede: [string, string][]
    clienti: { id: string; label: string }[]
    um: [string, string][]
    cote: [string, string][]
  }
}

export default function ContracteForm({
  contract,
  initial,
  initialLines,
  errors,
  lineErrors,
  choices,
}: Props) {
  const [data, setData] = useState<ContractFormInitial>(initial)
  const defaultCota = choices.cote[0]?.[0] ?? "0"
  const [linii, setLinii] = useState<LineItem[]>(
    initialLines.length > 0
      ? initialLines
      : [
          {
            id: null,
            denumire: "",
            um: "MON",
            cantitate: "1",
            pret_unitar: "",
            cota_tva: defaultCota,
            DELETE: false,
          },
        ]
  )
  const [fisier, setFisier] = useState<File | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const setField = <K extends keyof ContractFormInitial>(
    key: K,
    val: ContractFormInitial[K]
  ) => {
    setData((prev) => ({ ...prev, [key]: val }))
  }

  function addLine() {
    setLinii((prev) => [
      ...prev,
      {
        id: null,
        denumire: "",
        um: "MON",
        cantitate: "1",
        pret_unitar: "",
        cota_tva: defaultCota,
        DELETE: false,
      },
    ])
  }

  function updateLine(idx: number, key: keyof LineItem, val: string | boolean) {
    setLinii((prev) => prev.map((l, i) => (i === idx ? { ...l, [key]: val } : l)))
  }

  function removeLine(idx: number) {
    setLinii((prev) => {
      const target = prev[idx]
      if (target.id !== null) {
        return prev.map((l, i) => (i === idx ? { ...l, DELETE: true } : l))
      }
      return prev.filter((_, i) => i !== idx)
    })
  }

  const activeLines = linii.filter((l) => !l.DELETE)
  const totals = activeLines.reduce(
    (acc, l) => {
      const q = parseNumber(l.cantitate)
      const p = parseNumber(l.pret_unitar)
      const c = parseNumber(l.cota_tva)
      const net = q * p
      const tva = (net * c) / 100
      return {
        faraTva: acc.faraTva + net,
        tva: acc.tva + tva,
        total: acc.total + net + tva,
      }
    },
    { faraTva: 0, tva: 0, total: 0 }
  )

  async function handleFileChange(file: File | null) {
    if (!file) {
      setFisier(null)
      return
    }
    if (file.type.startsWith("image/")) {
      const compressed = await compressImageIfNeeded(file)
      setFisier(compressed)
    } else {
      setFisier(file)
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const url = contract ? `/contracte/${contract.id}/edit/` : "/contracte/nou/"
    setSubmitting(true)
    const opts = { onFinish: () => setSubmitting(false) }

    if (fisier) {
      const fd = new FormData()
      for (const [k, v] of Object.entries(data)) {
        if (typeof v === "boolean") {
          fd.append(k, v ? "true" : "false")
        } else {
          fd.append(k, v)
        }
      }
      fd.append("fisier", fisier)
      fd.append("linii_json", JSON.stringify(linii))
      router.post(url, fd, { ...opts, forceFormData: true })
    } else {
      router.post(url, { ...data, linii } as never, opts)
    }
  }

  const generalErr = errors.__all__ || errors.non_field_errors

  return (
    <AppLayout>
      <Head
        title={contract ? `Editare #${contract.numar} · Contabilitate` : "Contract nou · Contabilitate"}
      />
      <PageHeader
        crumbs={[
          { label: "Contracte", href: "/contracte/" },
          ...(contract
            ? [
                { label: `#${contract.numar}`, href: `/contracte/${contract.id}/` },
                { label: "Editare" },
              ]
            : [{ label: "Contract nou" }]),
        ]}
        title={contract ? `Editare contract #${contract.numar}` : "Contract nou"}
      />

      {generalErr && (
        <Alert variant="destructive">
          <AlertDescription>{generalErr}</AlertDescription>
        </Alert>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Date generale & Partener</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <FormField id="directie" label="Tip contract" required error={errors.directie}>
                <Select
                  value={data.directie}
                  onValueChange={(v) => setField("directie", v)}
                >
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

              <FormField id="numar" label="Număr contract" required error={errors.numar}>
                <Input
                  id="numar"
                  value={data.numar}
                  onChange={(e) => setField("numar", e.target.value)}
                  placeholder="ex. 124/2026"
                />
              </FormField>

              <FormField id="stare" label="Stare" required error={errors.stare}>
                <Select value={data.stare} onValueChange={(v) => setField("stare", v)}>
                  <SelectTrigger id="stare">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.stari.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>
            </div>

            {data.directie === "client" ? (
              <div className="grid gap-4 sm:grid-cols-3">
                <FormField
                  id="client"
                  label="Client din nomenclator"
                  error={errors.client}
                  hint="Necesar pentru generarea automată a facturilor."
                >
                  <Select
                    value={data.client || "__none__"}
                    onValueChange={(v) => setField("client", v === "__none__" ? "" : v)}
                  >
                    <SelectTrigger id="client">
                      <SelectValue placeholder="Selectează client…" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none__">— Selectează client —</SelectItem>
                      {choices.clienti.map((c) => (
                        <SelectItem key={c.id} value={c.id}>
                          {c.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>

                <FormField
                  id="partener_nume"
                  label="Sau denumire client (manual)"
                  error={errors.partener_nume}
                >
                  <Input
                    id="partener_nume"
                    value={data.partener_nume}
                    onChange={(e) => setField("partener_nume", e.target.value)}
                    placeholder="Opțional dacă ai ales clientul"
                  />
                </FormField>

                <FormField id="partener_cif" label="CIF partener" error={errors.partener_cif}>
                  <Input
                    id="partener_cif"
                    value={data.partener_cif}
                    onChange={(e) => setField("partener_cif", e.target.value)}
                    placeholder="RO12345678"
                  />
                </FormField>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  id="partener_nume"
                  label="Denumire furnizor"
                  required
                  error={errors.partener_nume}
                >
                  <Input
                    id="partener_nume"
                    value={data.partener_nume}
                    onChange={(e) => setField("partener_nume", e.target.value)}
                    placeholder="ex. Digi Romania SA"
                  />
                </FormField>

                <FormField id="partener_cif" label="CIF furnizor" error={errors.partener_cif}>
                  <Input
                    id="partener_cif"
                    value={data.partener_cif}
                    onChange={(e) => setField("partener_cif", e.target.value)}
                    placeholder="RO..."
                  />
                </FormField>
              </div>
            )}

            <FormField id="obiect" label="Obiectul contractului" error={errors.obiect}>
              <Input
                id="obiect"
                value={data.obiect}
                onChange={(e) => setField("obiect", e.target.value)}
                placeholder="ex. Servicii consultanță IT / Mentenanță lunară"
              />
            </FormField>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Valabilitate, Valoare & Alertare</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <FormField
                id="data_incheiere"
                label="Data încheierii"
                required
                error={errors.data_incheiere}
              >
                <Input
                  id="data_incheiere"
                  type="date"
                  value={data.data_incheiere}
                  onChange={(e) => setField("data_incheiere", e.target.value)}
                />
              </FormField>

              <FormField id="data_inceput" label="Data de început" error={errors.data_inceput}>
                <Input
                  id="data_inceput"
                  type="date"
                  value={data.data_inceput}
                  onChange={(e) => setField("data_inceput", e.target.value)}
                />
              </FormField>

              <FormField
                id="data_sfarsit"
                label="Data expirării"
                error={errors.data_sfarsit}
                hint="Lasă gol pentru durată nedeterminată."
              >
                <Input
                  id="data_sfarsit"
                  type="date"
                  value={data.data_sfarsit}
                  onChange={(e) => setField("data_sfarsit", e.target.value)}
                />
              </FormField>
            </div>

            <div className="grid gap-4 sm:grid-cols-4 items-end">
              <div className="flex items-center gap-2 pb-2">
                <Checkbox
                  id="prelungire_automata"
                  checked={data.prelungire_automata}
                  onCheckedChange={(checked) => setField("prelungire_automata", checked === true)}
                />
                <Label htmlFor="prelungire_automata" className="text-sm font-normal cursor-pointer">
                  Prelungire automată
                </Label>
              </div>

              <FormField
                id="zile_preaviz"
                label="Alertă expirare (zile înainte)"
                error={errors.zile_preaviz}
              >
                <Input
                  id="zile_preaviz"
                  type="number"
                  min={0}
                  value={data.zile_preaviz}
                  onChange={(e) => setField("zile_preaviz", e.target.value)}
                />
              </FormField>

              <FormField
                id="valoare"
                label="Valoare (opțional, fără TVA)"
                error={errors.valoare}
                hint="Folosită la facturare dacă nu adaugi linii."
              >
                <Input
                  id="valoare"
                  value={data.valoare}
                  onChange={(e) => setField("valoare", e.target.value)}
                  placeholder="0.00"
                />
              </FormField>

              <FormField id="moneda" label="Monedă" error={errors.moneda}>
                <Select value={data.moneda} onValueChange={(v) => setField("moneda", v)}>
                  <SelectTrigger id="moneda">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.monede.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recurență & Document atașat</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-4">
              <FormField id="periodicitate" label="Periodicitate" error={errors.periodicitate}>
                <Select
                  value={data.periodicitate}
                  onValueChange={(v) => setField("periodicitate", v)}
                >
                  <SelectTrigger id="periodicitate">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.periodicitati.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField
                id="zi_facturare"
                label="Ziua din lună (1–28)"
                error={errors.zi_facturare}
              >
                <Input
                  id="zi_facturare"
                  type="number"
                  min={1}
                  max={28}
                  value={data.zi_facturare}
                  onChange={(e) => setField("zi_facturare", e.target.value)}
                />
              </FormField>

              <FormField
                id="termen_plata_zile"
                label="Termen plată (zile)"
                error={errors.termen_plata_zile}
              >
                <Input
                  id="termen_plata_zile"
                  type="number"
                  min={0}
                  value={data.termen_plata_zile}
                  onChange={(e) => setField("termen_plata_zile", e.target.value)}
                />
              </FormField>

              <FormField
                id="urmatoarea_facturare"
                label="Următoarea facturare"
                error={errors.urmatoarea_facturare}
                hint="Se calculează automat dacă rămâne gol."
              >
                <Input
                  id="urmatoarea_facturare"
                  type="date"
                  value={data.urmatoarea_facturare}
                  onChange={(e) => setField("urmatoarea_facturare", e.target.value)}
                />
              </FormField>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                id="fisier"
                label="Fișier contract semnat (PDF sau imagine)"
                error={errors.fisier}
                hint={
                  contract?.has_fisier
                    ? `Fișier curent: ${contract.nume_fisier || "atașat"}. Încărcarea unui fișier nou îl va înlocui.`
                    : "Maxim 15 MB (.pdf, .jpg, .png, .webp)."
                }
              >
                <label className="flex items-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm cursor-pointer hover:bg-accent/50">
                  <Upload className="size-4 text-muted-foreground shrink-0" />
                  <span className="truncate text-muted-foreground">
                    {fisier ? fisier.name : "Alege PDF sau imagine…"}
                  </span>
                  <input
                    id="fisier"
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png,.webp"
                    className="sr-only"
                    onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
                  />
                </label>
              </FormField>

              <FormField id="observatii" label="Observații interne" error={errors.observatii}>
                <Textarea
                  id="observatii"
                  rows={2}
                  value={data.observatii}
                  onChange={(e) => setField("observatii", e.target.value)}
                />
              </FormField>
            </div>
          </CardContent>
        </Card>

        {data.directie === "client" && (
          <Card className="overflow-hidden">
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base">Linii pentru generare facturi</CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Dacă sunt completate, facturile generate din contract vor prelua exact aceste linii.
                </p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={addLine}>
                <Plus className="size-4" />
                Adaugă linie
              </Button>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Denumire produs / serviciu</TableHead>
                    <TableHead className="w-28">UM</TableHead>
                    <TableHead className="w-24">Cant.</TableHead>
                    <TableHead className="w-32">Preț unitar</TableHead>
                    <TableHead className="w-24">TVA</TableHead>
                    <TableHead className="w-28 text-right">Net</TableHead>
                    <TableHead className="w-12" />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {linii.map((l, idx) => {
                    if (l.DELETE) return null
                    const lErr = lineErrors[idx] || {}
                    const net = parseNumber(l.cantitate) * parseNumber(l.pret_unitar)
                    return (
                      <TableRow key={idx}>
                        <TableCell>
                          <Input
                            value={l.denumire}
                            onChange={(e) => updateLine(idx, "denumire", e.target.value)}
                            placeholder="ex. Abonament mentenanță lunară"
                          />
                          {lErr.denumire && (
                            <p className="text-xs text-destructive mt-1">{lErr.denumire}</p>
                          )}
                        </TableCell>
                        <TableCell>
                          <Select value={l.um} onValueChange={(v) => updateLine(idx, "um", v)}>
                            <SelectTrigger>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {choices.um.map(([k, v]) => (
                                <SelectItem key={k} value={k}>
                                  {v}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </TableCell>
                        <TableCell>
                          <Input
                            value={l.cantitate}
                            onChange={(e) => updateLine(idx, "cantitate", e.target.value)}
                          />
                        </TableCell>
                        <TableCell>
                          <Input
                            value={l.pret_unitar}
                            onChange={(e) => updateLine(idx, "pret_unitar", e.target.value)}
                            placeholder="0.00"
                          />
                          {lErr.pret_unitar && (
                            <p className="text-xs text-destructive mt-1">{lErr.pret_unitar}</p>
                          )}
                        </TableCell>
                        <TableCell>
                          <Select
                            value={l.cota_tva}
                            onValueChange={(v) => updateLine(idx, "cota_tva", v)}
                          >
                            <SelectTrigger>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {choices.cote.map(([k, v]) => (
                                <SelectItem key={k} value={k}>
                                  {v}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </TableCell>
                        <TableCell className="text-right font-mono text-sm">
                          {fmtMoney(net, data.moneda)}
                        </TableCell>
                        <TableCell>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            onClick={() => removeLine(idx)}
                            title="Elimină linia"
                          >
                            <Trash2 className="size-4 text-muted-foreground" />
                          </Button>
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
              <div className="flex flex-wrap justify-end gap-6 border-t px-6 py-3 text-sm bg-muted/30">
                <div>
                  <span className="text-muted-foreground">Subtotal: </span>
                  <span className="font-semibold">{fmtMoney(totals.faraTva, data.moneda)}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">TVA: </span>
                  <span className="font-semibold">{fmtMoney(totals.tva, data.moneda)}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Total: </span>
                  <span className="font-bold text-primary">{fmtMoney(totals.total, data.moneda)}</span>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        <div className="flex items-center justify-end gap-3">
          <Button variant="outline" asChild>
            <Link href={contract ? `/contracte/${contract.id}/` : "/contracte/"}>Anulează</Link>
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Se salvează…" : contract ? "Salvează modificările" : "Salvează contractul"}
          </Button>
        </div>
      </form>
    </AppLayout>
  )
}
