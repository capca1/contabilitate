import { useMemo, useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Upload } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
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
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { compressImageIfNeeded, fmtDate, fmtMoney, parseNumber } from "@/lib/format"

interface PoolDoc {
  id: string
  tip: string
  obj_id: number
  eticheta: string
  data: string | null
  total: string
  platit: string
  restant: string
  sugerat: boolean
}

interface Props {
  t: {
    id: number
    data: string
    data_efectuarii: string | null
    luna_diferita: boolean
    luna_efectuarii_label: string
    luna_extras_label: string
    suma: string
    moneda: string
    stare: string
    stare_display: string
    banca_display: string
    iban: string
    sold: string | null
    contrapartida: string
    iban_contrapartida: string
    cui_contrapartida: string
    referinta: string
    tip: string
    descriere: string
    nota: string
  }
  alocari: {
    id: number
    eticheta: string
    motiv: string
    suma: string
    doc_url: string | null
  }[]
  propuneri_singure: {
    id: number
    eticheta: string
    scor: number
    motiv: string
  }[]
  combos: {
    id: string
    tip: string
    obj_id: number
    eticheta: string
    restant: string
  }[][]
  pool: PoolDoc[]
  alocat: string
  nealocat: string
  total_abs: string
  miscari_pers: {
    persoana_id: number
    persoana_nume: string
    categorie_display: string
    suma: string
  }[]
  persoane: {
    id: string
    nume: string
    roluri?: string
    categorii?: [string, string][]
    cat_sug?: string
  }[]
  persoana_sug: string
  persoana_sug_nume: string
  cat_sug: string
  motiv_cat: string
  categorii_pers: [string, string][]
}

export default function Tranzactie(props: Props) {
  const {
    t,
    alocari,
    propuneri_singure,
    combos,
    pool,
    alocat,
    nealocat,
    total_abs,
    miscari_pers,
    persoane,
    persoana_sug,
    persoana_sug_nume,
    cat_sug,
    motiv_cat,
    categorii_pers,
  } = props

  const libera = parseNumber(nealocat)
  const [selected, setSelected] = useState<Record<string, string>>({})
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadState, setUploadState] = useState<"" | "prep" | "up">("")
  const [nota, setNota] = useState("")
  const [persId, setPersId] = useState(persoana_sug || persoane[0]?.id || "")
  const selectedPersObj = persoane.find((p) => p.id === persId)
  const categoriiPersCurente = selectedPersObj?.categorii || categorii_pers
  const [persCat, setPersCat] = useState(
    cat_sug || selectedPersObj?.cat_sug || categoriiPersCurente[0]?.[0] || ""
  )

  function handlePersChange(nextId: string) {
    setPersId(nextId)
    const obj = persoane.find((p) => p.id === nextId)
    if (obj) {
      const cats = obj.categorii || categorii_pers
      if (obj.cat_sug) {
        setPersCat(obj.cat_sug)
      } else if (cats.length > 0 && !cats.some(([c]) => c === persCat)) {
        setPersCat(cats[0][0])
      }
    }
  }

  const allocCalc = useMemo(() => {
    let total = 0
    let ok = true
    let avert = ""
    for (const p of pool) {
      if (!(p.id in selected)) continue
      const v = parseNumber(selected[p.id])
      const rest = parseNumber(p.restant)
      if (!(v > 0)) {
        ok = false
        avert = "Completează suma pentru documentele bifate."
      } else if (v > rest + 0.005) {
        ok = false
        avert = "O sumă depășește restantul documentului."
      }
      total += v
    }
    if (total > libera + 0.005) {
      ok = false
      avert = "Ai alocat mai mult decât suma tranzacției."
    }
    if (total <= 0) ok = false
    return {
      total,
      ramas: Math.max(libera - total, 0),
      ok,
      avert,
    }
  }, [pool, selected, libera])

  function toggleDoc(p: PoolDoc, checked: boolean) {
    setSelected((prev) => {
      if (!checked) {
        const next = { ...prev }
        delete next[p.id]
        return next
      }
      const altele = Object.entries(prev).reduce(
        (acc, [id, val]) => (id === p.id ? acc : acc + parseNumber(val)),
        0
      )
      const propus = Math.max(Math.min(parseNumber(p.restant), libera - altele), 0)
      return { ...prev, [p.id]: propus.toFixed(2) }
    })
  }

  function submitPool(e: React.FormEvent) {
    e.preventDefault()
    if (!allocCalc.ok) return
    const payload: Record<string, unknown> = { doc: Object.keys(selected) }
    for (const p of pool) {
      if (p.id in selected) {
        payload[`suma_${p.tip}_${p.obj_id}`] = selected[p.id]
      }
    }
    router.post(`/banca/tranzactii/${t.id}/aloca/`, payload as Record<string, never>)
  }

  function submitCombo(
    combo: { id: string; tip: string; obj_id: number; restant: string }[]
  ) {
    const payload: Record<string, unknown> = { doc: combo.map((c) => c.id) }
    for (const c of combo) {
      payload[`suma_${c.tip}_${c.obj_id}`] = c.restant
    }
    router.post(`/banca/tranzactii/${t.id}/aloca/`, payload as Record<string, never>)
  }

  async function submitDocument(e: React.FormEvent) {
    e.preventDefault()
    if (!uploadFile) return
    setUploadState("prep")
    const compressed = await compressImageIfNeeded(uploadFile)
    setUploadState("up")
    const fd = new FormData()
    fd.append("fisier", compressed, compressed.name)
    router.post(`/banca/tranzactii/${t.id}/incarca-document/`, fd, {
      forceFormData: true,
      onFinish: () => {
        setUploadState("")
        setUploadFile(null)
      },
    })
  }

  const pos = Number(t.suma) > 0
  const neg = Number(t.suma) < 0
  const isOpen = t.stare === "nepotrivita" || t.stare === "partiala"
  const badgeTone =
    t.stare === "potrivita"
      ? "ok"
      : t.stare === "partiala"
        ? "warn"
        : t.stare === "nepotrivita"
          ? neg
            ? "bad"
            : "warn"
          : "mute"

  return (
    <AppLayout>
      <Head title={`Tranzacție ${fmtDate(t.data)} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Tranzacții bancare", href: "/banca/tranzactii/" },
          { label: fmtDate(t.data) },
        ]}
        title={
          <span className={pos ? "text-emerald-700 dark:text-emerald-400" : undefined}>
            {fmtMoney(t.suma, t.moneda)}
          </span>
        }
        subtitle={(t.contrapartida || t.descriere || "").slice(0, 90)}
        actions={<StatusBadge tone={badgeTone}>{t.stare_display}</StatusBadge>}
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Valoarea tranzacției" value={fmtMoney(total_abs)} unit={t.moneda} />
        <KpiCard
          label="Alocat pe documente"
          value={fmtMoney(alocat)}
          tone="ok"
          description={`${alocari.length} alocări`}
        />
        <KpiCard
          label="Rămas nealocat"
          value={fmtMoney(nealocat)}
          tone={libera > 0 ? "bad" : "default"}
          description={libera > 0 ? "fără document asociat" : "alocată integral"}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <div className="space-y-6 min-w-0">
          {alocari.length > 0 && (
            <Card className="overflow-hidden">
              <CardHeader className="border-b py-4">
                <CardTitle className="text-base">Alocări confirmate</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="px-5">Document</TableHead>
                      <TableHead className="text-right">Sumă alocată</TableHead>
                      <TableHead className="px-5 text-right"></TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {alocari.map((p) => (
                      <TableRow key={p.id}>
                        <TableCell className="px-5">
                          <div className="font-semibold">
                            {p.eticheta}
                            {p.doc_url && (
                              <>
                                {" · "}
                                <Link href={p.doc_url} className="text-primary hover:underline">
                                  deschide
                                </Link>
                              </>
                            )}
                          </div>
                          {p.motiv && (
                            <div className="text-xs text-muted-foreground">{p.motiv}</div>
                          )}
                        </TableCell>
                        <TableCell className="text-right font-semibold whitespace-nowrap">
                          {fmtMoney(p.suma, t.moneda)}
                        </TableCell>
                        <TableCell className="px-5 text-right">
                          <ConfirmButton
                            label="Desface"
                            title="Desfaci alocarea?"
                            description="Documentul va reveni (parțial) neplătit."
                            confirmLabel="Desface"
                            variant="outline"
                            size="sm"
                            onConfirm={() => router.post(`/banca/alocari/${p.id}/desface/`)}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}

          {isOpen && (
            <>
              {combos.map((combo, idx) => (
                <Card key={idx}>
                  <CardHeader className="flex-row items-center justify-between pb-3">
                    <CardTitle className="text-base">
                      Combinație propusă: {combo.length} documente = suma exactă
                    </CardTitle>
                    <StatusBadge tone="info">sumă exactă</StatusBadge>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="space-y-1.5 text-sm">
                      {combo.map((p) => (
                        <div key={p.id} className="flex justify-between">
                          <span>{p.eticheta}</span>
                          <span className="font-semibold">{fmtMoney(p.restant)}</span>
                        </div>
                      ))}
                    </div>
                    <Button type="button" onClick={() => submitCombo(combo)}>
                      Alocă combinația
                    </Button>
                  </CardContent>
                </Card>
              ))}

              {propuneri_singure.map((p) => (
                <Alert
                  key={p.id}
                  className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200"
                >
                  <div className="flex flex-1 flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="font-semibold text-sm">{p.eticheta}</div>
                      <div className="text-xs opacity-80">
                        Scor {p.scor} — {p.motiv}
                      </div>
                    </div>
                    <Button
                      size="sm"
                      onClick={() =>
                        router.post(`/banca/potriviri/${p.id}/confirma/`, {
                          next: `/banca/tranzactii/${t.id}/`,
                        })
                      }
                    >
                      Confirmă
                    </Button>
                  </div>
                </Alert>
              ))}

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">
                    Încarcă documentul acestei {pos ? "încasări" : "plăți"}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  <p className="text-xs text-muted-foreground">
                    Bon, factură de la un furnizor care nu e în e-Factura, chitanță. Datele se
                    citesc din PDF/XML; pentru poze, suma acoperă restul nealocat și o verifici
                    după.
                  </p>
                  <form onSubmit={submitDocument} className="flex flex-wrap items-center gap-3">
                    <Input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png,.webp,.xml"
                      required
                      aria-label="Document"
                      className="max-w-[360px] cursor-pointer"
                      onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                    />
                    <Button type="submit" disabled={!uploadFile || uploadState !== ""}>
                      <Upload className="size-4" />
                      {uploadState === "prep"
                        ? "Se pregătesc fișierele…"
                        : uploadState === "up"
                          ? "Se încarcă…"
                          : "Încarcă și alocă"}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              <Card className="overflow-hidden">
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
                  <CardTitle className="text-base">Alocă pe documente</CardTitle>
                  <span className="text-xs text-muted-foreground">
                    Bifează unul sau mai multe documente; suma se poate modifica (plată parțială).
                  </span>
                </CardHeader>
                <form onSubmit={submitPool}>
                  <CardContent className="p-0">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-10 px-4"></TableHead>
                          <TableHead>Document</TableHead>
                          <TableHead className="text-right">Total</TableHead>
                          <TableHead className="text-right">Plătit deja</TableHead>
                          <TableHead className="text-right">Restant</TableHead>
                          <TableHead className="px-4 text-right">Alocă acum</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {pool.length > 0 ? (
                          pool.map((p) => {
                            const checked = p.id in selected
                            return (
                              <TableRow
                                key={p.id}
                                className={p.sugerat ? "bg-accent/50" : undefined}
                              >
                                <TableCell className="px-4">
                                  <Checkbox
                                    id={`c-${p.tip}-${p.obj_id}`}
                                    checked={checked}
                                    onCheckedChange={(c) => toggleDoc(p, c === true)}
                                    aria-label={`Alege ${p.eticheta}`}
                                  />
                                </TableCell>
                                <TableCell>
                                  <label
                                    htmlFor={`c-${p.tip}-${p.obj_id}`}
                                    className="font-semibold cursor-pointer"
                                  >
                                    {p.eticheta}
                                  </label>
                                  <div className="flex flex-wrap items-center gap-1.5 mt-0.5">
                                    {p.data && (
                                      <span className="text-xs text-muted-foreground">
                                        {fmtDate(p.data)}
                                      </span>
                                    )}
                                    {p.sugerat && (
                                      <StatusBadge tone="info">în combinația propusă</StatusBadge>
                                    )}
                                  </div>
                                </TableCell>
                                <TableCell className="text-right">{fmtMoney(p.total)}</TableCell>
                                <TableCell className="text-right">
                                  {Number(p.platit) > 0 ? fmtMoney(p.platit) : "—"}
                                </TableCell>
                                <TableCell className="text-right font-semibold">
                                  {fmtMoney(p.restant)}
                                </TableCell>
                                <TableCell className="px-4 text-right">
                                  <Input
                                    type="text"
                                    inputMode="decimal"
                                    disabled={!checked}
                                    value={checked ? selected[p.id] : ""}
                                    onChange={(e) =>
                                      setSelected((prev) => ({ ...prev, [p.id]: e.target.value }))
                                    }
                                    aria-label="Sumă alocată"
                                    className="ml-auto h-8 w-[108px] text-right"
                                  />
                                </TableCell>
                              </TableRow>
                            )
                          })
                        ) : (
                          <TableRow>
                            <TableCell
                              colSpan={6}
                              className="px-5 py-8 text-center text-muted-foreground"
                            >
                              Nu există documente neplătite pentru această tranzacție.
                            </TableCell>
                          </TableRow>
                        )}
                      </TableBody>
                    </Table>
                  </CardContent>
                  <div className="flex flex-wrap items-center justify-between gap-3 border-t p-4">
                    <div className="text-sm">
                      Selectat: <strong>{fmtMoney(allocCalc.total)}</strong> din{" "}
                      <strong>{fmtMoney(nealocat)}</strong> nealocați · rămâne{" "}
                      <strong>{fmtMoney(allocCalc.ramas)}</strong>
                      {allocCalc.avert && (
                        <div className="text-xs text-destructive mt-0.5" role="status">
                          {allocCalc.avert}
                        </div>
                      )}
                    </div>
                    <Button type="submit" disabled={!allocCalc.ok}>
                      Alocă pe documentele selectate
                    </Button>
                  </div>
                </form>
              </Card>
            </>
          )}
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Detalii</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm">
              <div>
                <div className="text-xs text-muted-foreground">Cont</div>
                <div className="font-semibold">{t.banca_display}</div>
                <div className="font-mono text-xs">{t.iban}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">
                  Data{t.data_efectuarii ? " decontării" : ""}
                </div>
                <div className="font-semibold">{fmtDate(t.data)}</div>
              </div>
              {t.data_efectuarii && (
                <div>
                  <div className="text-xs text-muted-foreground">Data efectuării</div>
                  <div className="font-semibold">{fmtDate(t.data_efectuarii)}</div>
                  {t.luna_diferita && (
                    <div className="text-xs text-muted-foreground">
                      Aparține lunii {t.luna_efectuarii_label} în dosar; apare în extrasul băncii
                      din {t.luna_extras_label}.
                    </div>
                  )}
                </div>
              )}
              {t.sold !== null && (
                <div>
                  <div className="text-xs text-muted-foreground">Sold după</div>
                  <div className="font-semibold">{fmtMoney(t.sold, t.moneda)}</div>
                </div>
              )}
              {t.contrapartida && (
                <div>
                  <div className="text-xs text-muted-foreground">Contraparte</div>
                  <div className="font-semibold">{t.contrapartida}</div>
                </div>
              )}
              {t.iban_contrapartida && (
                <div>
                  <div className="text-xs text-muted-foreground">IBAN contraparte</div>
                  <div className="font-mono text-xs">{t.iban_contrapartida}</div>
                </div>
              )}
              {t.cui_contrapartida && (
                <div>
                  <div className="text-xs text-muted-foreground">CUI contraparte</div>
                  <div>{t.cui_contrapartida}</div>
                </div>
              )}
              {t.referinta && (
                <div>
                  <div className="text-xs text-muted-foreground">Referință</div>
                  <div>{t.referinta}</div>
                </div>
              )}
              {t.tip && (
                <div>
                  <div className="text-xs text-muted-foreground">Tip</div>
                  <div>{t.tip}</div>
                </div>
              )}
              {t.descriere && (
                <div>
                  <div className="text-xs text-muted-foreground">Descriere</div>
                  <div className="break-words">{t.descriere}</div>
                </div>
              )}
              {t.nota && (
                <div className="text-muted-foreground">
                  <strong>Notă:</strong> {t.nota}
                </div>
              )}
            </CardContent>
          </Card>

          {miscari_pers.length > 0 ? (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Decontare cu persoană</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                {miscari_pers.map((m, idx) => (
                  <div key={idx} className="flex justify-between">
                    <span>
                      <Link
                        href={`/persoane/${m.persoana_id}/`}
                        className="text-primary hover:underline"
                      >
                        {m.persoana_nume}
                      </Link>{" "}
                      · {m.categorie_display}
                    </span>
                    <span className="font-semibold">{fmtMoney(m.suma)}</span>
                  </div>
                ))}
                <ConfirmButton
                  label="Desface alocarea"
                  title="Desfaci alocarea către persoană?"
                  description="Mișcările din registrul persoanei vor fi eliminate și tranzacția va reveni la starea nepotrivită."
                  confirmLabel="Desface"
                  variant="outline"
                  className="w-full"
                  onConfirm={() => router.post(`/persoane/tranzactie/${t.id}/desface/`)}
                />
              </CardContent>
            </Card>
          ) : (
            t.stare === "nepotrivita" &&
            persoane.length > 0 && (
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">Decontare cu persoană</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {persoana_sug_nume && (
                    <Alert className="border-blue-200 bg-blue-50/70 dark:border-blue-800/60 dark:bg-blue-950/40">
                      <AlertDescription className="text-xs">
                        Pare o operațiune cu <strong>{persoana_sug_nume}</strong>. Categorie
                        propusă: <strong>{cat_sug}</strong> — {motiv_cat}.
                      </AlertDescription>
                    </Alert>
                  )}
                  <Select value={persId} onValueChange={handlePersChange}>
                    <SelectTrigger aria-label="Persoană">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {persoane.map((p) => (
                        <SelectItem key={p.id} value={p.id}>
                          {p.nume}{p.roluri ? ` (${p.roluri})` : ""}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Select value={persCat} onValueChange={setPersCat}>
                    <SelectTrigger aria-label="Categorie">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {categoriiPersCurente.map(([cod, eticheta]) => (
                        <SelectItem key={cod} value={cod}>
                          {eticheta}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full"
                    onClick={() =>
                      router.post(`/persoane/tranzactie/${t.id}/aloca/`, {
                        persoana: persId,
                        categorie: persCat,
                      })
                    }
                  >
                    Alocă toată suma ({fmtMoney(total_abs)})
                  </Button>
                  <p className="text-xs text-muted-foreground">
                    Pentru împărțire pe mai multe categorii, folosește pagina persoanei.
                  </p>
                </CardContent>
              </Card>
            )
          )}

          <Card>
            <CardContent className="pt-6 space-y-2.5">
              {isOpen && (
                <>
                  <h2 className="font-semibold text-base">
                    {t.stare === "partiala" ? "Restul nealocat" : "Fără document"}
                  </h2>
                  <Input
                    value={nota}
                    onChange={(e) => setNota(e.target.value)}
                    placeholder="Motiv (ex. bon pierdut, taxă bancară)"
                    aria-label="Motiv"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full"
                    onClick={() =>
                      router.post(`/banca/tranzactii/${t.id}/marcheaza/`, {
                        actiune: "fara_document",
                        nota,
                        next: `/banca/tranzactii/${t.id}/`,
                      })
                    }
                  >
                    Justifică: nu există document
                  </Button>
                  {t.stare === "nepotrivita" && (
                    <Button
                      type="button"
                      variant="outline"
                      className="w-full"
                      onClick={() =>
                        router.post(`/banca/tranzactii/${t.id}/marcheaza/`, {
                          actiune: "ignora",
                          nota,
                          next: `/banca/tranzactii/${t.id}/`,
                        })
                      }
                    >
                      Ignoră (transfer intern, comision)
                    </Button>
                  )}
                </>
              )}

              {(alocari.length > 0 || t.stare !== "nepotrivita") && (
                <ConfirmButton
                  label="Redeschide tranzacția"
                  title="Redeschizi tranzacția?"
                  description="Toate alocările confirmate pentru această tranzacție vor fi desfăcute."
                  confirmLabel="Redeschide"
                  variant="outline"
                  className="w-full"
                  onConfirm={() =>
                    router.post(`/banca/tranzactii/${t.id}/marcheaza/`, {
                      actiune: "redeschide",
                      next: `/banca/tranzactii/${t.id}/`,
                    })
                  }
                />
              )}
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
