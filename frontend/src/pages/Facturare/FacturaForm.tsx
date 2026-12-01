import { useMemo, useState } from "react"
import { Head, Link, router, usePage } from "@inertiajs/react"
import { Check, ChevronsUpDown, Plus, Trash2 } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import { Input } from "@/components/ui/input"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney, parseNumber } from "@/lib/format"
import { cn } from "@/lib/utils"
import type { SharedPageProps } from "@/types/inertia"

interface LineItem {
  id: number | null
  denumire: string
  um: string
  cantitate: string
  pret_unitar: string
  cota_tva: string
  DELETE: boolean
}

interface Props {
  factura: { id: number } | null
  token_ok: boolean
  initial: {
    tip: string
    client: string
    serie: string
    data_emitere: string
    data_scadenta: string
    moneda: string
    factura_origine: string
    observatii: string
  }
  initialLines: LineItem[]
  errors: Record<string, string>
  lineErrors: Record<string, string>[]
  nonFormError: string
  choices: {
    tipuri: [string, string][]
    clienti: { id: string; label: string }[]
    serii: { id: string; label: string }[]
    monede: [string, string][]
    origini: { id: string; label: string }[]
    um: [string, string][]
    cote: [string, string][]
  }
}

export default function FacturaForm({
  factura,
  token_ok,
  initial,
  initialLines,
  errors,
  lineErrors,
  nonFormError,
  choices,
}: Props) {
  const { firma } = usePage<SharedPageProps>().props
  const [form, setForm] = useState(initial)
  const [linii, setLinii] = useState<LineItem[]>(initialLines)
  const [submitting, setSubmitting] = useState(false)
  const [clientOpen, setClientOpen] = useState(false)

  const defaultCota = choices.cote[0]?.[0] ?? "0"

  const totals = useMemo(() => {
    let baza = 0
    let tva = 0
    for (const l of linii) {
      if (l.DELETE) continue
      const q = parseNumber(l.cantitate)
      const p = parseNumber(l.pret_unitar)
      const c = parseNumber(l.cota_tva)
      const v = Math.round(q * p * 100) / 100
      baza += v
      tva += Math.round(v * c) / 100
    }
    return { baza, tva, total: baza + tva }
  }, [linii])

  function updateField<K extends keyof typeof form>(key: K, val: string) {
    setForm((prev) => ({ ...prev, [key]: val }))
  }

  function updateLine(idx: number, patch: Partial<LineItem>) {
    setLinii((prev) => prev.map((item, i) => (i === idx ? { ...item, ...patch } : item)))
  }

  function addLine() {
    setLinii((prev) => [
      ...prev,
      {
        id: null,
        denumire: "",
        um: "H87",
        cantitate: "1",
        pret_unitar: "",
        cota_tva: defaultCota,
        DELETE: false,
      },
    ])
  }

  function removeUnsavedLine(idx: number) {
    setLinii((prev) => prev.filter((_, i) => i !== idx))
  }

  function submitAction(action: "salveaza" | "emite" | "emite_trimite") {
    const url = factura ? `/facturi/${factura.id}/edit/` : "/facturi/noua/"
    router.post(
      url,
      { ...form, linii, action } as unknown as Record<string, never>,
      {
        onStart: () => setSubmitting(true),
        onFinish: () => setSubmitting(false),
      }
    )
  }

  const selectedClient = choices.clienti.find((c) => c.id === form.client)
  const title = factura ? `Ciornă #${factura.id}` : "Factură nouă"
  const prodWarning =
    firma?.mediu_anaf === "prod"
      ? "PRODUCȚIE — factura nu se poate anula după transmitere"
      : "mediul de test (fără efect fiscal)"

  return (
    <AppLayout>
      <Head title={`${title} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Facturi emise", href: "/facturi/" },
          { label: factura ? "Ciornă" : "Factură nouă" },
        ]}
        title={title}
        actions={<StatusBadge tone="mute">Ciornă</StatusBadge>}
      />

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <div className="space-y-6 min-w-0">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Client și date factură</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {errors.__all__ && (
                <Alert variant="destructive">
                  <AlertDescription>{errors.__all__}</AlertDescription>
                </Alert>
              )}

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <FormField id="tip" label="Tip" required error={errors.tip}>
                  <Select value={form.tip} onValueChange={(v) => updateField("tip", v)}>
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

                <FormField id="client" label="Client" required error={errors.client}>
                  <Popover open={clientOpen} onOpenChange={setClientOpen}>
                    <PopoverTrigger asChild>
                      <Button
                        id="client"
                        type="button"
                        variant="outline"
                        role="combobox"
                        aria-expanded={clientOpen}
                        className="w-full justify-between font-normal"
                      >
                        <span className="truncate">
                          {selectedClient ? selectedClient.label : "Alege clientul…"}
                        </span>
                        <ChevronsUpDown className="size-4 shrink-0 opacity-50" />
                      </Button>
                    </PopoverTrigger>
                    <PopoverContent className="w-[320px] p-0" align="start">
                      <Command>
                        <CommandInput placeholder="Caută client…" />
                        <CommandList>
                          <CommandEmpty>Niciun client găsit.</CommandEmpty>
                          <CommandGroup>
                            {choices.clienti.map((c) => (
                              <CommandItem
                                key={c.id}
                                value={c.label}
                                onSelect={() => {
                                  updateField("client", c.id)
                                  setClientOpen(false)
                                }}
                              >
                                <Check
                                  className={cn(
                                    "mr-2 size-4",
                                    form.client === c.id ? "opacity-100" : "opacity-0"
                                  )}
                                />
                                {c.label}
                              </CommandItem>
                            ))}
                          </CommandGroup>
                        </CommandList>
                      </Command>
                    </PopoverContent>
                  </Popover>
                </FormField>

                <FormField id="serie" label="Serie" required error={errors.serie}>
                  <Select value={form.serie} onValueChange={(v) => updateField("serie", v)}>
                    <SelectTrigger id="serie">
                      <SelectValue placeholder="Alege seria…" />
                    </SelectTrigger>
                    <SelectContent>
                      {choices.serii.map((s) => (
                        <SelectItem key={s.id} value={s.id}>
                          {s.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>

                <FormField id="data_emitere" label="Data emitere" required error={errors.data_emitere}>
                  <Input
                    id="data_emitere"
                    type="date"
                    value={form.data_emitere}
                    onChange={(e) => updateField("data_emitere", e.target.value)}
                  />
                </FormField>

                <FormField id="data_scadenta" label="Data scadență" error={errors.data_scadenta}>
                  <Input
                    id="data_scadenta"
                    type="date"
                    value={form.data_scadenta}
                    onChange={(e) => updateField("data_scadenta", e.target.value)}
                  />
                </FormField>

                <FormField id="moneda" label="Monedă" required error={errors.moneda}>
                  <Select value={form.moneda} onValueChange={(v) => updateField("moneda", v)}>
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

                {form.tip === "381" && (
                  <FormField
                    id="factura_origine"
                    label="Factura corectată"
                    required
                    error={errors.factura_origine}
                    className="sm:col-span-2 lg:col-span-3"
                  >
                    <Select
                      value={form.factura_origine}
                      onValueChange={(v) => updateField("factura_origine", v)}
                    >
                      <SelectTrigger id="factura_origine">
                        <SelectValue placeholder="Alege factura emisă…" />
                      </SelectTrigger>
                      <SelectContent>
                        {choices.origini.map((o) => (
                          <SelectItem key={o.id} value={o.id}>
                            {o.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormField>
                )}

                <FormField
                  id="observatii"
                  label="Observații"
                  error={errors.observatii}
                  className="sm:col-span-2 lg:col-span-3"
                >
                  <Textarea
                    id="observatii"
                    rows={2}
                    value={form.observatii}
                    onChange={(e) => updateField("observatii", e.target.value)}
                  />
                </FormField>
              </div>

              <p className="text-xs text-muted-foreground">
                Clientul nu e în listă?{" "}
                <a
                  href="/clienti/nou/"
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary underline"
                >
                  Adaugă-l
                </a>{" "}
                (cu preluare din ANAF/VIES) și reîncarcă pagina.
              </p>
            </CardContent>
          </Card>

          <Card className="overflow-hidden">
            <CardHeader className="flex-row items-center justify-between border-b py-4">
              <div>
                <CardTitle className="text-base">Linii</CardTitle>
                {!firma?.platitor_tva && (
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Firma e neplătitoare de TVA: doar cota 0%
                  </p>
                )}
              </div>
              <Button type="button" variant="outline" size="sm" onClick={addLine}>
                <Plus className="size-4" />
                Adaugă linie
              </Button>
            </CardHeader>

            {nonFormError && (
              <div className="px-5 pt-4">
                <Alert variant="destructive">
                  <AlertDescription>{nonFormError}</AlertDescription>
                </Alert>
              </div>
            )}

            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-4 min-w-[230px]">Denumire</TableHead>
                    <TableHead className="min-w-[85px]">Cant.</TableHead>
                    <TableHead className="min-w-[100px]">U.M.</TableHead>
                    <TableHead className="min-w-[120px]">Preț unitar</TableHead>
                    <TableHead className="min-w-[90px]">TVA</TableHead>
                    <TableHead className="text-right">Valoare</TableHead>
                    <TableHead className="px-4 text-center">Șterge</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {linii.map((l, idx) => {
                    const le = lineErrors[idx] || {}
                    const lineVal = l.DELETE
                      ? 0
                      : Math.round(parseNumber(l.cantitate) * parseNumber(l.pret_unitar) * 100) / 100
                    return (
                      <TableRow key={l.id ?? `new-${idx}`} className={l.DELETE ? "opacity-50" : undefined}>
                        <TableCell className="px-4 align-top">
                          <Input
                            value={l.denumire}
                            onChange={(e) => updateLine(idx, { denumire: e.target.value })}
                            placeholder="Produs sau serviciu"
                            aria-label={`Denumire linie ${idx + 1}`}
                          />
                          {le.denumire && (
                            <p className="text-xs text-destructive mt-1">{le.denumire}</p>
                          )}
                        </TableCell>
                        <TableCell className="align-top">
                          <Input
                            type="text"
                            inputMode="decimal"
                            value={l.cantitate}
                            onChange={(e) => updateLine(idx, { cantitate: e.target.value })}
                            aria-label={`Cantitate linie ${idx + 1}`}
                          />
                          {le.cantitate && (
                            <p className="text-xs text-destructive mt-1">{le.cantitate}</p>
                          )}
                        </TableCell>
                        <TableCell className="align-top">
                          <Select value={l.um} onValueChange={(v) => updateLine(idx, { um: v })}>
                            <SelectTrigger aria-label={`U.M. linie ${idx + 1}`}>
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
                        <TableCell className="align-top">
                          <Input
                            type="text"
                            inputMode="decimal"
                            value={l.pret_unitar}
                            onChange={(e) => updateLine(idx, { pret_unitar: e.target.value })}
                            aria-label={`Preț linie ${idx + 1}`}
                          />
                          {le.pret_unitar && (
                            <p className="text-xs text-destructive mt-1">{le.pret_unitar}</p>
                          )}
                        </TableCell>
                        <TableCell className="align-top">
                          <Select
                            value={l.cota_tva}
                            onValueChange={(v) => updateLine(idx, { cota_tva: v })}
                          >
                            <SelectTrigger aria-label={`TVA linie ${idx + 1}`}>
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
                        <TableCell className="text-right font-semibold whitespace-nowrap">
                          {fmtMoney(lineVal)}
                        </TableCell>
                        <TableCell className="px-4 text-center">
                          {l.id ? (
                            <Checkbox
                              checked={l.DELETE}
                              onCheckedChange={(c) => updateLine(idx, { DELETE: c === true })}
                              aria-label="Șterge linia"
                            />
                          ) : (
                            linii.length > 1 && (
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                onClick={() => removeUnsavedLine(idx)}
                                aria-label="Elimină linia"
                              >
                                <Trash2 className="size-4 text-muted-foreground" />
                              </Button>
                            )
                          )}
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
              <p className="px-5 py-3 text-xs text-muted-foreground border-t">
                Liniile goale sunt ignorate la salvare.
              </p>
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Sumar</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Total fără TVA</span>
                <span>{fmtMoney(totals.baza)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">TVA</span>
                <span>{fmtMoney(totals.tva)}</span>
              </div>
              <Separator />
              <div className="flex justify-between items-baseline pt-1">
                <span className="font-semibold">De plată</span>
                <span className="text-xl font-semibold">
                  {fmtMoney(totals.total, form.moneda)}
                </span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Verificări înainte de trimitere</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm">
              <div className="flex items-start gap-2">
                <StatusBadge tone={token_ok ? "ok" : "bad"} className="px-2 py-0.5 text-[11px]">
                  {token_ok ? "OK" : "Lipsă"}
                </StatusBadge>
                <span>
                  {token_ok ? (
                    "Token ANAF valid, conexiune activă"
                  ) : (
                    <>
                      Token ANAF indisponibil —{" "}
                      <Link href="/anaf/" className="text-primary underline">
                        reautorizează
                      </Link>
                    </>
                  )}
                </span>
              </div>
              <div className="flex items-start gap-2">
                <StatusBadge
                  tone={firma?.mediu_anaf === "prod" ? "warn" : "info"}
                  className="px-2 py-0.5 text-[11px]"
                >
                  {firma?.mediu_anaf === "prod" ? "Prod" : "Test"}
                </StatusBadge>
                <span>
                  Mediu de emitere:{" "}
                  <strong>
                    {firma?.mediu_anaf === "prod"
                      ? "Producție — nu se poate anula"
                      : "Test — fără efect fiscal"}
                  </strong>
                </span>
              </div>
              <div className="flex items-start gap-2">
                <StatusBadge tone="ok" className="px-2 py-0.5 text-[11px]">
                  UBL
                </StatusBadge>
                <span>XML-ul se validează la ANAF la trimitere</span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6 space-y-2.5">
              <ConfirmButton
                label="Emite și trimite la ANAF"
                title="Emiți și trimiți factura la ANAF?"
                description={`Numărul se alocă definitiv, iar factura va fi trimisă în ${prodWarning}.`}
                confirmLabel="Emite și trimite"
                variant="default"
                className="w-full"
                disabled={submitting}
                onConfirm={() => submitAction("emite_trimite")}
              />
              <ConfirmButton
                label="Emite fără a trimite"
                title="Emiți factura?"
                description="Numărul se alocă din serie și factura nu mai poate fi modificată."
                confirmLabel="Emite factura"
                variant="outline"
                className="w-full"
                disabled={submitting}
                onConfirm={() => submitAction("emite")}
              />
              <Button
                type="button"
                variant="ghost"
                className="w-full"
                disabled={submitting}
                onClick={() => submitAction("salveaza")}
              >
                Salvează ciornă
              </Button>
              {factura && (
                <ConfirmButton
                  label="Șterge ciorna"
                  title="Ștergi ciorna?"
                  description="Ciorna și toate liniile ei vor fi șterse definitiv."
                  confirmLabel="Șterge"
                  destructive
                  variant="destructive"
                  className="w-full"
                  disabled={submitting}
                  onConfirm={() => router.post(`/facturi/${factura.id}/sterge/`)}
                />
              )}
              <p className="text-xs text-muted-foreground pt-1">
                La emitere se alocă numărul din serie și se generează PDF-ul și XML-ul.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
