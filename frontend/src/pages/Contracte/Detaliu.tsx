import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Download,
  Edit,
  FileText,
  PauseCircle,
  Plus,
  Receipt,
  Trash2,
  Upload,
} from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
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
import { AnafChip, StatusBadge, type StatusTone } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { compressImageIfNeeded, fmtDate, fmtMoney } from "@/lib/format"

interface Props {
  c: {
    id: number
    directie: string
    directie_display: string
    numar: string
    data_incheiere: string
    data_inceput: string | null
    data_sfarsit: string | null
    prelungire_automata: boolean
    zile_preaviz: number
    zile_expirare: number | null
    expira_curand: boolean
    scadent_facturare: boolean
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
    zi_facturare: number
    termen_plata_zile: number
    ultima_facturare: string | null
    urmatoarea_facturare: string | null
    observatii: string
    has_fisier: boolean
    nume_fisier: string
    is_pdf: boolean
    is_image: boolean
  }
  linii: {
    id: number
    denumire: string
    um_display: string
    cantitate: string
    pret_unitar: string
    cota_tva: string
    valoare_neta: string
  }[]
  calc: {
    fara_tva: string
    tva: string
    total: string
  }
  acte: {
    id: number
    numar: string
    data: string
    descriere: string
    has_fisier: boolean
    nume_fisier: string
  }[]
  facturi: {
    id: number
    numar_complet: string
    data_emitere: string
    total: string
    moneda: string
    emisa: boolean
    stare_anaf: string
  }[]
}

const STARE_TONE: Record<string, StatusTone> = {
  activ: "ok",
  ciorna: "mute",
  suspendat: "warn",
  incheiat: "mute",
  reziliat: "bad",
}

export default function ContracteDetaliu({ c, linii, calc, acte, facturi }: Props) {
  const [dataEmitere, setDataEmitere] = useState(new Date().toISOString().slice(0, 10))
  const [actOpen, setActOpen] = useState(false)
  const [actNumar, setActNumar] = useState("")
  const [actData, setActData] = useState(new Date().toISOString().slice(0, 10))
  const [actDesc, setActDesc] = useState("")
  const [actFile, setActFile] = useState<File | null>(null)
  const [actSending, setActSending] = useState(false)

  function schimbaStare(stare: string) {
    router.post(`/contracte/${c.id}/stare/`, { stare })
  }

  async function handleActFile(file: File | null) {
    if (!file) {
      setActFile(null)
      return
    }
    if (file.type.startsWith("image/")) {
      setActFile(await compressImageIfNeeded(file))
    } else {
      setActFile(file)
    }
  }

  function submitAct(e: React.FormEvent) {
    e.preventDefault()
    if (!actNumar.trim() || !actData) return
    const fd = new FormData()
    fd.append("numar", actNumar.trim())
    fd.append("data", actData)
    fd.append("descriere", actDesc.trim())
    if (actFile) fd.append("fisier", actFile)
    setActSending(true)
    router.post(`/contracte/${c.id}/act-nou/`, fd, {
      forceFormData: true,
      onFinish: () => setActSending(false),
      onSuccess: () => {
        setActOpen(false)
        setActNumar("")
        setActDesc("")
        setActFile(null)
      },
    })
  }

  const fileUrl = `/contracte/${c.id}/fisier/`

  return (
    <AppLayout>
      <Head title={`Contract #${c.numar} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Contracte", href: "/contracte/" },
          { label: `#${c.numar}` },
        ]}
        title={`Contract #${c.numar}`}
        subtitle={c.obiect || c.partener}
        actions={
          <>
            <StatusBadge tone={c.directie === "client" ? "info" : "mute"} dot={false}>
              {c.directie_display}
            </StatusBadge>
            <StatusBadge tone={STARE_TONE[c.stare] ?? "mute"}>{c.stare_display}</StatusBadge>
            {c.has_fisier && (
              <Button variant="outline" asChild>
                <a href={fileUrl} target="_blank" rel="noreferrer">
                  <Download className="size-4" />
                  Descarcă fișier
                </a>
              </Button>
            )}
            <Button variant="outline" asChild>
              <Link href={`/contracte/${c.id}/edit/`}>
                <Edit className="size-4" />
                Editează
              </Link>
            </Button>
          </>
        }
      />

      {c.expira_curand && c.zile_expirare !== null && (
        <Alert className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
          <AlertDescription className="text-current">
            {c.zile_expirare < 0
              ? `Contractul a expirat de ${Math.abs(c.zile_expirare)} zile (data expirării: ${fmtDate(c.data_sfarsit)}).`
              : c.zile_expirare === 0
                ? "Contractul expiră astăzi."
                : `Contractul expiră în ${c.zile_expirare} zile (${fmtDate(c.data_sfarsit)}).`}{" "}
            {c.prelungire_automata
              ? "Este configurată prelungirea automată."
              : "Verifică dacă este necesar un act adițional de prelungire."}
          </AlertDescription>
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_340px] items-start">
        <div className="space-y-6 min-w-0">
          <Card>
            <CardContent className="pt-6 space-y-5">
              <div className="grid gap-5 sm:grid-cols-3">
                <div>
                  <div className="text-xs text-muted-foreground">Partener</div>
                  <div className="font-semibold">{c.partener}</div>
                  {c.cif && <div className="text-sm text-muted-foreground">{c.cif}</div>}
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Valoare contract</div>
                  <div className="font-semibold">
                    {c.valoare ? `${fmtMoney(c.valoare, c.moneda)} (fără TVA)` : "Din linii / nedefinită"}
                  </div>
                  <div className="text-xs text-muted-foreground">{c.periodicitate_display}</div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Valabilitate</div>
                  <div className="font-semibold">
                    {fmtDate(c.data_inceput || c.data_incheiere)} →{" "}
                    {c.data_sfarsit ? fmtDate(c.data_sfarsit) : "Nedeterminată"}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    Încheiat la {fmtDate(c.data_incheiere)}
                    {c.prelungire_automata ? " · Prelungire automată" : ""}
                  </div>
                </div>
              </div>

              {(c.obiect || c.observatii) && <Separator />}

              {c.obiect && (
                <div>
                  <div className="text-xs text-muted-foreground">Obiectul contractului</div>
                  <div className="text-sm mt-0.5">{c.obiect}</div>
                </div>
              )}
              {c.observatii && (
                <div>
                  <div className="text-xs text-muted-foreground">Observații</div>
                  <div className="text-sm whitespace-pre-wrap mt-0.5 text-muted-foreground">
                    {c.observatii}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {linii.length > 0 && (
            <Card className="overflow-hidden">
              <CardHeader>
                <CardTitle className="text-base">Linii facturare contract</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Denumire</TableHead>
                      <TableHead className="text-right">Cantitate</TableHead>
                      <TableHead className="text-right">Preț unitar</TableHead>
                      <TableHead className="text-right">TVA</TableHead>
                      <TableHead className="text-right">Valoare netă</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {linii.map((l) => (
                      <TableRow key={l.id}>
                        <TableCell className="font-medium">{l.denumire}</TableCell>
                        <TableCell className="text-right font-mono text-sm">
                          {l.cantitate} {l.um_display}
                        </TableCell>
                        <TableCell className="text-right font-mono text-sm">
                          {fmtMoney(l.pret_unitar, c.moneda)}
                        </TableCell>
                        <TableCell className="text-right text-sm">{l.cota_tva}%</TableCell>
                        <TableCell className="text-right font-mono text-sm font-medium">
                          {fmtMoney(l.valoare_neta, c.moneda)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <div className="flex flex-wrap justify-end gap-6 border-t px-6 py-3 text-sm bg-muted/30">
                  <div>
                    <span className="text-muted-foreground">Subtotal: </span>
                    <span className="font-semibold">{fmtMoney(calc.fara_tva, c.moneda)}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">TVA: </span>
                    <span className="font-semibold">{fmtMoney(calc.tva, c.moneda)}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Total: </span>
                    <span className="font-bold text-primary">{fmtMoney(calc.total, c.moneda)}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          <Card className="overflow-hidden">
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle className="text-base">Acte adiționale ({acte.length})</CardTitle>
              <Dialog open={actOpen} onOpenChange={setActOpen}>
                <DialogTrigger asChild>
                  <Button size="sm" variant="outline">
                    <Plus className="size-4" />
                    Adaugă act adițional
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Act adițional nou la #{c.numar}</DialogTitle>
                  </DialogHeader>
                  <form onSubmit={submitAct} className="space-y-4">
                    <div className="grid gap-4 sm:grid-cols-2">
                      <FormField id="act-numar" label="Număr act" required>
                        <Input
                          id="act-numar"
                          value={actNumar}
                          onChange={(e) => setActNumar(e.target.value)}
                          placeholder="ex. AA 1"
                          required
                        />
                      </FormField>
                      <FormField id="act-data" label="Dată" required>
                        <Input
                          id="act-data"
                          type="date"
                          value={actData}
                          onChange={(e) => setActData(e.target.value)}
                          required
                        />
                      </FormField>
                    </div>
                    <FormField id="act-desc" label="Descriere modificări">
                      <Textarea
                        id="act-desc"
                        rows={2}
                        value={actDesc}
                        onChange={(e) => setActDesc(e.target.value)}
                        placeholder="ex. Prelungire cu 12 luni / actualizare tarif"
                      />
                    </FormField>
                    <FormField id="act-file" label="Fișier (PDF / imagine, opțional)">
                      <label className="flex items-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm cursor-pointer hover:bg-accent/50">
                        <Upload className="size-4 text-muted-foreground shrink-0" />
                        <span className="truncate text-muted-foreground">
                          {actFile ? actFile.name : "Alege PDF sau imagine…"}
                        </span>
                        <input
                          id="act-file"
                          type="file"
                          accept=".pdf,.jpg,.jpeg,.png,.webp"
                          className="sr-only"
                          onChange={(e) => handleActFile(e.target.files?.[0] ?? null)}
                        />
                      </label>
                    </FormField>
                    <DialogFooter>
                      <Button type="button" variant="outline" onClick={() => setActOpen(false)}>
                        Anulează
                      </Button>
                      <Button type="submit" disabled={actSending}>
                        {actSending ? "Se încarcă…" : "Adaugă"}
                      </Button>
                    </DialogFooter>
                  </form>
                </DialogContent>
              </Dialog>
            </CardHeader>
            <CardContent className="p-0">
              {acte.length === 0 ? (
                <div className="px-6 py-6 text-sm text-muted-foreground">
                  Nu există acte adiționale înregistrate.
                </div>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Număr</TableHead>
                      <TableHead>Dată</TableHead>
                      <TableHead>Descriere</TableHead>
                      <TableHead className="text-right">Acțiuni</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {acte.map((a) => (
                      <TableRow key={a.id}>
                        <TableCell className="font-medium">{a.numar}</TableCell>
                        <TableCell className="whitespace-nowrap">{fmtDate(a.data)}</TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {a.descriere || "—"}
                        </TableCell>
                        <TableCell className="text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1">
                            {a.has_fisier && (
                              <Button variant="ghost" size="sm" asChild>
                                <a
                                  href={`/contracte/act/${a.id}/fisier/`}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  <Download className="size-4" />
                                </a>
                              </Button>
                            )}
                            <ConfirmButton
                              size="sm"
                              variant="ghost"
                              destructive
                              label={<Trash2 className="size-4 text-destructive" />}
                              title={`Ștergi actul adițional ${a.numar}?`}
                              description="Actul adițional și fișierul atașat vor fi șterse definitiv."
                              confirmLabel="Șterge"
                              onConfirm={() => router.post(`/contracte/act/${a.id}/sterge/`)}
                            />
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          {c.has_fisier && (
            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <CardTitle className="text-base">
                  Document contract ({c.nume_fisier || "atașat"})
                </CardTitle>
                <Button variant="ghost" size="sm" asChild>
                  <a href={fileUrl} target="_blank" rel="noreferrer">
                    <Download className="size-4" />
                    Deschide separat
                  </a>
                </Button>
              </CardHeader>
              <CardContent>
                {c.is_pdf ? (
                  <iframe
                    src={fileUrl}
                    title={`Contract ${c.numar}`}
                    className="w-full h-[540px] rounded-md border bg-muted/20"
                  />
                ) : c.is_image ? (
                  <img
                    src={fileUrl}
                    alt={`Contract ${c.numar}`}
                    className="max-w-full max-h-[640px] mx-auto rounded-md border"
                  />
                ) : (
                  <div className="flex items-center gap-3 py-4 text-sm text-muted-foreground">
                    <FileText className="size-5" />
                    <span>Previzualizarea nu este disponibilă pentru acest format.</span>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        <div className="space-y-6">
          {c.directie === "client" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base flex items-center gap-2">
                  <Receipt className="size-4" />
                  Facturare din contract
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {c.scadent_facturare && (
                  <Alert className="border-indigo-200 bg-indigo-50/70 text-indigo-950 dark:border-indigo-800/60 dark:bg-indigo-950/40 dark:text-indigo-200">
                    <CalendarClock className="size-4 text-indigo-600 dark:text-indigo-400" />
                    <AlertDescription className="text-xs text-current">
                      Contractul este scadent pentru facturare ({fmtDate(c.urmatoarea_facturare)}).
                    </AlertDescription>
                  </Alert>
                )}

                <div className="text-xs space-y-1 text-muted-foreground">
                  <div className="flex justify-between">
                    <span>Periodicitate:</span>
                    <span className="font-medium text-foreground">{c.periodicitate_display}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Termen plată:</span>
                    <span className="font-medium text-foreground">{c.termen_plata_zile} zile</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Ultima facturare:</span>
                    <span className="font-medium text-foreground">
                      {c.ultima_facturare ? fmtDate(c.ultima_facturare) : "—"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Următoarea facturare:</span>
                    <span className="font-medium text-foreground">
                      {c.urmatoarea_facturare ? fmtDate(c.urmatoarea_facturare) : "—"}
                    </span>
                  </div>
                </div>

                <FormField id="data-emitere-contract" label="Dată emitere factură">
                  <Input
                    id="data-emitere-contract"
                    type="date"
                    value={dataEmitere}
                    onChange={(e) => setDataEmitere(e.target.value)}
                  />
                </FormField>

                <div className="grid gap-2">
                  <ConfirmButton
                    variant="outline"
                    className="w-full"
                    disabled={!c.client_id}
                    label="Generează ciornă factură"
                    title="Generezi o ciornă de factură?"
                    description={`Se va crea o ciornă de factură pentru ${c.partener} cu data ${fmtDate(dataEmitere)}.`}
                    confirmLabel="Creează ciornă"
                    onConfirm={() =>
                      router.post(`/contracte/${c.id}/genereaza-factura/`, {
                        emite: false,
                        data_emitere: dataEmitere,
                      })
                    }
                  />
                  <ConfirmButton
                    variant="default"
                    className="w-full"
                    disabled={!c.client_id}
                    label="Emite factură acum"
                    title="Emiți factura direct din contract?"
                    description={`Factura va primi număr oficial din seria implicită a firmei cu data ${fmtDate(dataEmitere)} și va fi pregătită pentru ANAF.`}
                    confirmLabel="Emite factura"
                    onConfirm={() =>
                      router.post(`/contracte/${c.id}/genereaza-factura/`, {
                        emite: true,
                        data_emitere: dataEmitere,
                      })
                    }
                  />
                  {!c.client_id && (
                    <p className="text-xs text-amber-600 dark:text-amber-400">
                      Selectează un client din nomenclator în Editare pentru a genera facturi.
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}

          {c.directie === "client" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Facturi generate ({facturi.length})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {facturi.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    Nicio factură generată din acest contract.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {facturi.map((f) => (
                      <Link
                        key={f.id}
                        href={`/facturi/${f.id}/`}
                        className="flex items-center justify-between gap-2 rounded-md border p-2.5 text-sm hover:bg-accent/50 transition-colors"
                      >
                        <div className="min-w-0">
                          <div className="font-medium truncate">{f.numar_complet}</div>
                          <div className="text-xs text-muted-foreground">
                            {fmtDate(f.data_emitere)} · {fmtMoney(f.total, f.moneda)}
                          </div>
                        </div>
                        <AnafChip emisa={f.emisa} stare_anaf={f.stare_anaf} />
                      </Link>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Administrare stare</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {c.stare !== "activ" && (
                <Button
                  variant="outline"
                  className="w-full justify-start"
                  onClick={() => schimbaStare("activ")}
                >
                  <CheckCircle2 className="size-4 text-emerald-600" />
                  Marchează activ
                </Button>
              )}
              {c.stare === "activ" && (
                <>
                  <Button
                    variant="outline"
                    className="w-full justify-start"
                    onClick={() => schimbaStare("suspendat")}
                  >
                    <PauseCircle className="size-4 text-amber-600" />
                    Suspendă temporar
                  </Button>
                  <Button
                    variant="outline"
                    className="w-full justify-start"
                    onClick={() => schimbaStare("incheiat")}
                  >
                    Marchează încheiat
                  </Button>
                </>
              )}
              {c.stare !== "reziliat" && (
                <ConfirmButton
                  variant="outline"
                  className="w-full justify-start"
                  label="Reziliază contractul"
                  title={`Reziliezi contractul #${c.numar}?`}
                  description="Contractul va fi păstrat în istoric cu starea Reziliat și nu va mai genera alerte."
                  confirmLabel="Reziliază"
                  onConfirm={() => schimbaStare("reziliat")}
                />
              )}
              <Separator className="my-2" />
              <ConfirmButton
                variant="outline"
                destructive
                className="w-full justify-start text-destructive hover:text-destructive"
                label={
                  <>
                    <Trash2 className="size-4" />
                    Șterge contractul
                  </>
                }
                title={`Ștergi definitiv contractul #${c.numar}?`}
                description="Această acțiune șterge contractul, liniile și actele adiționale atașate. Facturile deja emise rămân intacte."
                confirmLabel="Șterge definitiv"
                onConfirm={() => router.post(`/contracte/${c.id}/sterge/`)}
              />
            </CardContent>
          </Card>
        </div>
      </div>
    </AppLayout>
  )
}
