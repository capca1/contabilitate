import { useMemo, useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Calculator, Download, Edit, FileSpreadsheet, Trash2 } from "lucide-react"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney, parseNumber } from "@/lib/format"

interface ContInfo {
  cod: string
  eticheta: string
  cont: string
  cont_cod: string
  natura: string
  sold: string
  nr: number
  descriere: string
  directie_label: string
}

interface SectiuneRol {
  cod: string
  eticheta: string
  datorie_firma: string
  de_recuperat: string
  detalii: {
    nr_contract: string
    functie: string
    remuneratie_bruta: string | null
    procent_participare: string | null
    capital_subscris: string | null
  } | null
  conturi: ContInfo[]
}

interface ObligatieItem {
  id: number
  tip: string
  tip_display: string
  rol: string
  data: string
  luna_referinta: string
  nr_document: string
  descriere: string
  suma_bruta: string
  cas: string
  cass: string
  impozit: string
  cam: string
  avans_retinut: string
  suma_neta: string
  linii_contabile: { debit: string; credit: string; suma: string; explicatie: string }[]
}

interface Props {
  p: {
    id: number
    nume: string
    cnp: string
    roluri: string
    roluri_active: string[]
    roluri_etichete: string[]
  }
  sectiuni: SectiuneRol[]
  solduri: ContInfo[]
  datorie_firma: string
  de_recuperat: string
  total: string
  cat: string
  rol_filtru: string
  registru: {
    id: number
    data: string
    rol: string
    rol_display: string
    categorie_display: string
    cont_cod: string
    nota_contabila: string
    descriere: string
    suma: string
    sold: string
    obligatie_id: number | null
    tranzactie_id: number | null
    tranzactie_banca: string | null
  }[]
  obligatii: ObligatieItem[]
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
  tipuriObligatii: [string, string][]
  moduriDecont: [string, string][]
  brutDefaults: Record<string, string>
}

export default function Detaliu({
  p,
  sectiuni,
  datorie_firma,
  de_recuperat,
  cat,
  rol_filtru,
  registru,
  obligatii,
  propuneri,
  categorii,
  miscareInitial,
  sensuri,
  tipuriObligatii,
  moduriDecont,
  brutDefaults,
}: Props) {
  const [selectedProp, setSelectedProp] = useState<Record<number, boolean>>(() =>
    Object.fromEntries(propuneri.map((x) => [x.t_id, true]))
  )
  const [propCats, setPropCats] = useState<Record<number, string>>(() =>
    Object.fromEntries(propuneri.map((x) => [x.t_id, x.categorie]))
  )
  const [miscare, setMiscare] = useState(miscareInitial)

  const defaultTipOb = tipuriObligatii[0]?.[0] || "decont_cheltuieli"
  const [obTip, setObTip] = useState(defaultTipOb)
  const [obData, setObData] = useState(new Date().toISOString().slice(0, 10))
  const [obLuna, setObLuna] = useState(new Date().toISOString().slice(0, 7))
  const [obNrDoc, setObNrDoc] = useState("")
  const [obDesc, setObDesc] = useState("")
  const [obBrut, setObBrut] = useState(brutDefaults[defaultTipOb] || "")
  const [obCotaImp, setObCotaImp] = useState("10")
  const [obAvans, setObAvans] = useState("0")
  const [obModDecont, setObModDecont] = useState(moduriDecont[0]?.[0] || "justifica_avans")

  const isSalariuOrMandat = obTip === "stat_salariu" || obTip === "stat_mandat"
  const isDivOrDob = obTip === "dividende" || obTip === "dobanda_imprumut"

  const previewTaxe = useMemo(() => {
    const brut = parseNumber(obBrut)
    if (!(brut > 0)) return null
    if (isSalariuOrMandat) {
      const cas = Math.round(brut * 0.25)
      const cass = Math.round(brut * 0.1)
      const bazaImp = Math.max(0, brut - cas - cass)
      const impozit = Math.round(bazaImp * 0.1)
      const cam = Math.round(brut * 0.0225)
      const avans = obTip === "stat_salariu" ? parseNumber(obAvans) : 0
      const net = Math.max(0, brut - cas - cass - impozit - avans)
      return { cas, cass, impozit, cam, avans, net }
    }
    if (isDivOrDob) {
      const cota = parseNumber(obCotaImp)
      const impozit = Math.round(brut * (cota / 100) * 100) / 100
      const net = Math.max(0, brut - impozit)
      return { cas: 0, cass: 0, impozit, cam: 0, avans: 0, net }
    }
    return { cas: 0, cass: 0, impozit: 0, cam: 0, avans: 0, net: brut }
  }, [obBrut, obTip, obCotaImp, obAvans, isSalariuOrMandat, isDivOrDob])

  function changeTipOb(nextTip: string) {
    setObTip(nextTip)
    if (brutDefaults[nextTip] && !obBrut) {
      setObBrut(brutDefaults[nextTip])
    }
  }

  function submitPropuneri(e: React.FormEvent) {
    e.preventDefault()
    const ids = propuneri.filter((x) => selectedProp[x.t_id]).map((x) => String(x.t_id))
    const payload: Record<string, unknown> = { t: ids }
    for (const x of propuneri) {
      payload[`cat_${x.t_id}`] = propCats[x.t_id] || x.categorie
    }
    router.post(`/persoane/${p.id}/propuneri/`, payload as Record<string, never>)
  }

  function submitObligatie(e: React.FormEvent) {
    e.preventDefault()
    router.post(
      `/persoane/${p.id}/obligatie/`,
      {
        tip: obTip,
        data: obData,
        luna_referinta: obLuna,
        nr_document: obNrDoc,
        descriere: obDesc,
        suma_bruta: obBrut,
        cota_impozit: obCotaImp,
        avans_retinut: obAvans || "0",
        mod_decont: obModDecont,
      },
      {
        onSuccess: () => {
          setObNrDoc("")
          setObDesc("")
          setObAvans("0")
        },
      }
    )
  }

  function submitMiscare(e: React.FormEvent) {
    e.preventDefault()
    router.post(`/persoane/${p.id}/miscare/`, miscare, {
      onSuccess: () => setMiscare((prev) => ({ ...prev, suma: "", descriere: "" })),
    })
  }

  const datFirma = Number(datorie_firma)
  const recPers = Number(de_recuperat)

  return (
    <AppLayout>
      <Head title={`${p.nume} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Decontări persoane", href: "/persoane/" },
          { label: p.nume },
        ]}
        title={p.nume}
        subtitle={`${p.cnp ? `CNP ${p.cnp} · ` : ""}Soldurile sunt ținute separat pe fiecare rol și cont contabil, fără compensare între roluri.`}
        actions={
          <>
            {datFirma > 0 && (
              <StatusBadge tone="warn" className="h-8 px-3 text-sm">
                De plată către persoană: {fmtMoney(datorie_firma)}
              </StatusBadge>
            )}
            {recPers > 0 && (
              <StatusBadge tone="bad" className="h-8 px-3 text-sm">
                De justificat / încasat: {fmtMoney(de_recuperat)}
              </StatusBadge>
            )}
            <Button variant="outline" asChild>
              <a href={`/persoane/${p.id}/export.csv`}>
                <Download className="size-4" />
                Export CSV
              </a>
            </Button>
            <Button variant="outline" asChild>
              <Link href={`/persoane/${p.id}/edit/`}>
                <Edit className="size-4" />
                Editează roluri
              </Link>
            </Button>
          </>
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-muted-foreground mr-1">Roluri active:</span>
        {p.roluri_etichete.length > 0 ? (
          p.roluri_etichete.map((et, i) => (
            <StatusBadge key={i} tone="info" dot={false}>
              {et}
            </StatusBadge>
          ))
        ) : (
          <Alert className="border-amber-200 bg-amber-50/70 py-2">
            <AlertDescription className="text-xs">
              Această persoană nu are încă roluri structurate.{" "}
              <Link href={`/persoane/${p.id}/edit/`} className="font-semibold underline">
                Configurează rolurile (Salariat / Administrator / Asociat)
              </Link>{" "}
              pentru a activa conturile și documentele contabile dedicate.
            </AlertDescription>
          </Alert>
        )}
      </div>

      {/* Secțiuni separate pe Roluri și Conturi */}
      <div className="space-y-5">
        {sectiuni.map((sec) => (
          <Card key={sec.cod}>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 py-3.5 border-b bg-muted/20">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-sm font-semibold">{sec.eticheta}</CardTitle>
                {sec.detalii?.functie && (
                  <span className="text-xs text-muted-foreground">· {sec.detalii.functie}</span>
                )}
                {sec.detalii?.nr_contract && (
                  <span className="text-xs text-muted-foreground">
                    · Contract #{sec.detalii.nr_contract}
                  </span>
                )}
                {sec.detalii?.procent_participare && (
                  <span className="text-xs text-muted-foreground">
                    · Deținere {sec.detalii.procent_participare}%
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 text-xs">
                {Number(sec.datorie_firma) > 0 && (
                  <span className="font-semibold text-amber-700 dark:text-amber-400">
                    De plată: {fmtMoney(sec.datorie_firma)}
                  </span>
                )}
                {Number(sec.de_recuperat) > 0 && (
                  <span className="font-semibold text-destructive">
                    De justificat: {fmtMoney(sec.de_recuperat)}
                  </span>
                )}
                <Link
                  href={`/persoane/${p.id}/?rol=${sec.cod}`}
                  className="text-primary hover:underline"
                >
                  Filtrează registru
                </Link>
              </div>
            </CardHeader>
            <CardContent className="pt-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {sec.conturi.map((c) => {
                  const val = Number(c.sold)
                  return (
                    <KpiCard
                      key={c.cod}
                      label={`${c.cont_cod} · ${c.eticheta}`}
                      value={fmtMoney(c.sold)}
                      tone={val < 0 ? "bad" : val > 0 ? "warn" : "default"}
                      active={cat === c.cod}
                      href={`/persoane/${p.id}/?categorie=${c.cod}`}
                      description={`${c.nr} mișcări · ${c.directie_label}`}
                    />
                  )
                })}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {propuneri.length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
            <CardTitle className="text-base">
              Din extrase — așteaptă alocarea ({propuneri.length})
            </CardTitle>
            <span className="text-xs text-muted-foreground">
              Categoriile sunt filtrate strict după rolurile persoanei.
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
                    <TableHead className="px-4">Cont / Categorie</TableHead>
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
                          <SelectTrigger className="w-[260px] h-8" aria-label="Categorie">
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
            </div>
          </form>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_380px] items-start">
        <div className="space-y-6 min-w-0">
          <Card className="overflow-hidden">
            <CardHeader className="flex-row items-center justify-between border-b py-4">
              <CardTitle className="text-base">
                Registru mișcări{cat ? ` · ${cat}` : rol_filtru ? ` · rol ${rol_filtru}` : ""}
              </CardTitle>
              {(cat || rol_filtru) && (
                <Link href={`/persoane/${p.id}/`} className="text-sm text-primary hover:underline">
                  Toate rolurile & conturile →
                </Link>
              )}
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-4">Data</TableHead>
                    <TableHead>Rol & Cont</TableHead>
                    <TableHead>Descriere & Notă contabilă</TableHead>
                    <TableHead className="text-right">Sumă</TableHead>
                    <TableHead className="text-right">Sold</TableHead>
                    <TableHead className="px-4 text-right"></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {registru.length > 0 ? (
                    registru.map((r) => (
                      <TableRow key={r.id}>
                        <TableCell className="px-4 whitespace-nowrap">
                          {fmtDate(r.data)}
                        </TableCell>
                        <TableCell>
                          <div className="font-medium text-xs">{r.rol_display}</div>
                          <StatusBadge tone="mute" dot={false} className="mt-1 text-[11px]">
                            {r.cont_cod} · {r.categorie_display}
                          </StatusBadge>
                        </TableCell>
                        <TableCell>
                          <div className="text-sm">{r.descriere.slice(0, 75) || "—"}</div>
                          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground mt-0.5">
                            <span className="font-mono bg-muted px-1.5 py-0.5 rounded">
                              {r.nota_contabila}
                            </span>
                            {r.tranzactie_id && (
                              <Link
                                href={`/banca/tranzactii/${r.tranzactie_id}/`}
                                className="text-primary hover:underline"
                              >
                                extras · {r.tranzactie_banca}
                              </Link>
                            )}
                            {r.obligatie_id && <span>din document obligație</span>}
                          </div>
                        </TableCell>
                        <TableCell
                          className={`text-right font-semibold whitespace-nowrap ${
                            Number(r.suma) > 0 ? "text-emerald-700 dark:text-emerald-400" : ""
                          }`}
                        >
                          {fmtMoney(r.suma)}
                        </TableCell>
                        <TableCell className="text-right whitespace-nowrap text-xs">
                          {fmtMoney(r.sold)}
                        </TableCell>
                        <TableCell className="px-4 text-right">
                          {!r.tranzactie_id && !r.obligatie_id && (
                            <ConfirmButton
                              label={<Trash2 className="size-3.5 text-destructive" />}
                              title="Ștergi mișcarea?"
                              description="Mișcarea manuală va fi ștearsă din registru."
                              confirmLabel="Șterge"
                              destructive
                              variant="ghost"
                              size="sm"
                              onConfirm={() => router.post(`/persoane/miscare/${r.id}/sterge/`)}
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

          {obligatii.length > 0 && (
            <Card className="overflow-hidden">
              <CardHeader className="border-b py-4">
                <CardTitle className="text-base flex items-center gap-2">
                  <FileSpreadsheet className="size-4" />
                  Documente & Obligații înregistrate ({obligatii.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="px-4">Dată</TableHead>
                      <TableHead>Tip / Document</TableHead>
                      <TableHead>Note contabile (Debit = Credit)</TableHead>
                      <TableHead className="text-right">Brut / Net</TableHead>
                      <TableHead className="px-4 text-right"></TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {obligatii.map((o) => (
                      <TableRow key={o.id}>
                        <TableCell className="px-4 whitespace-nowrap align-top">
                          {fmtDate(o.data)}
                          {o.luna_referinta && (
                            <div className="text-xs text-muted-foreground">{o.luna_referinta}</div>
                          )}
                        </TableCell>
                        <TableCell className="align-top">
                          <div className="font-medium text-sm">{o.tip_display}</div>
                          {o.nr_document && (
                            <div className="text-xs text-muted-foreground">Doc #{o.nr_document}</div>
                          )}
                          {o.descriere && (
                            <div className="text-xs text-muted-foreground">{o.descriere}</div>
                          )}
                        </TableCell>
                        <TableCell className="align-top">
                          <div className="space-y-1">
                            {o.linii_contabile.map((lc, idx) => (
                              <div key={idx} className="text-xs font-mono flex justify-between gap-3">
                                <span>
                                  {lc.debit} = {lc.credit}
                                </span>
                                <span>{fmtMoney(lc.suma)}</span>
                              </div>
                            ))}
                          </div>
                        </TableCell>
                        <TableCell className="text-right align-top whitespace-nowrap">
                          <div className="text-xs text-muted-foreground">
                            Brut: {fmtMoney(o.suma_bruta)}
                          </div>
                          <div className="font-semibold">Net: {fmtMoney(o.suma_neta)}</div>
                        </TableCell>
                        <TableCell className="px-4 text-right align-top">
                          <ConfirmButton
                            label={<Trash2 className="size-3.5 text-destructive" />}
                            title="Ștergi obligația?"
                            description="Se șterg obligația contabilă și mișcările generate în soldul persoanei."
                            confirmLabel="Șterge"
                            destructive
                            variant="ghost"
                            size="sm"
                            onConfirm={() => router.post(`/persoane/obligatie/${o.id}/sterge/`)}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}
        </div>

        <aside className="space-y-4">
          <Card>
            <CardContent className="pt-5">
              <Tabs defaultValue="obligatie">
                <TabsList className="grid w-full grid-cols-2 mb-4">
                  <TabsTrigger value="obligatie">Document contabil</TabsTrigger>
                  <TabsTrigger value="manual">Mișcare simplă</TabsTrigger>
                </TabsList>

                <TabsContent value="obligatie" className="space-y-3 mt-0">
                  <p className="text-xs text-muted-foreground">
                    Generează automat obligația netă și notele contabile (CAS, CASS, impozit, CAM)
                    în funcție de rolul persoanei.
                  </p>
                  <form onSubmit={submitObligatie} className="space-y-3">
                    <FormField id="ob-tip" label="Tip document / obligație" required>
                      <Select value={obTip} onValueChange={changeTipOb}>
                        <SelectTrigger id="ob-tip">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {tipuriObligatii.map(([cod, et]) => (
                            <SelectItem key={cod} value={cod}>
                              {et}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </FormField>

                    <div className="grid gap-3 grid-cols-2">
                      <FormField id="ob-data" label="Dată" required>
                        <Input
                          id="ob-data"
                          type="date"
                          value={obData}
                          onChange={(e) => setObData(e.target.value)}
                          required
                        />
                      </FormField>
                      <FormField id="ob-luna" label="Perioadă (ex. 2026-11)">
                        <Input
                          id="ob-luna"
                          value={obLuna}
                          onChange={(e) => setObLuna(e.target.value)}
                        />
                      </FormField>
                    </div>

                    <FormField
                      id="ob-brut"
                      label={obTip === "decont_cheltuieli" ? "Sumă decont (RON)" : "Sumă brută (RON)"}
                      required
                    >
                      <Input
                        id="ob-brut"
                        inputMode="decimal"
                        value={obBrut}
                        onChange={(e) => setObBrut(e.target.value)}
                        placeholder="0.00"
                        required
                      />
                    </FormField>

                    {obTip === "stat_salariu" && (
                      <FormField
                        id="ob-avans"
                        label="Avans salariu reținut (425)"
                        hint="Scade din restul de plată și stinge avansul chenzina I."
                      >
                        <Input
                          id="ob-avans"
                          inputMode="decimal"
                          value={obAvans}
                          onChange={(e) => setObAvans(e.target.value)}
                        />
                      </FormField>
                    )}

                    {isDivOrDob && (
                      <FormField id="ob-cota" label="Cotă impozit (%)">
                        <Input
                          id="ob-cota"
                          inputMode="decimal"
                          value={obCotaImp}
                          onChange={(e) => setObCotaImp(e.target.value)}
                        />
                      </FormField>
                    )}

                    {obTip === "decont_cheltuieli" && (
                      <FormField id="ob-mod" label="Mod decontare">
                        <Select value={obModDecont} onValueChange={setObModDecont}>
                          <SelectTrigger id="ob-mod">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {moduriDecont.map(([cod, et]) => (
                              <SelectItem key={cod} value={cod}>
                                {et}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </FormField>
                    )}

                    <div className="grid gap-3 grid-cols-2">
                      <FormField id="ob-doc" label="Nr. document / AGA">
                        <Input
                          id="ob-doc"
                          value={obNrDoc}
                          onChange={(e) => setObNrDoc(e.target.value)}
                        />
                      </FormField>
                      <FormField id="ob-desc" label="Descriere">
                        <Input
                          id="ob-desc"
                          value={obDesc}
                          onChange={(e) => setObDesc(e.target.value)}
                        />
                      </FormField>
                    </div>

                    {previewTaxe && (
                      <div className="rounded-md border bg-muted/40 p-3 text-xs space-y-1">
                        <div className="font-semibold flex items-center gap-1.5">
                          <Calculator className="size-3.5 text-primary" />
                          Previzualizare calcul & rețineri
                        </div>
                        {isSalariuOrMandat && (
                          <>
                            <div className="flex justify-between">
                              <span>CAS (25%):</span>
                              <span>{fmtMoney(previewTaxe.cas)}</span>
                            </div>
                            <div className="flex justify-between">
                              <span>CASS (10%):</span>
                              <span>{fmtMoney(previewTaxe.cass)}</span>
                            </div>
                            <div className="flex justify-between">
                              <span>Impozit (10%):</span>
                              <span>{fmtMoney(previewTaxe.impozit)}</span>
                            </div>
                            <div className="flex justify-between text-muted-foreground">
                              <span>CAM angajator (2,25%):</span>
                              <span>{fmtMoney(previewTaxe.cam)}</span>
                            </div>
                          </>
                        )}
                        {isDivOrDob && (
                          <div className="flex justify-between">
                            <span>Impozit reținut ({obCotaImp}%):</span>
                            <span>{fmtMoney(previewTaxe.impozit)}</span>
                          </div>
                        )}
                        <div className="flex justify-between font-bold text-sm pt-1 border-t">
                          <span>Net de plată în sold:</span>
                          <span>{fmtMoney(previewTaxe.net)}</span>
                        </div>
                      </div>
                    )}

                    <Button type="submit" className="w-full">
                      Înregistrează documentul
                    </Button>
                  </form>
                </TabsContent>

                <TabsContent value="manual" className="space-y-3 mt-0">
                  <p className="text-xs text-muted-foreground">
                    Pentru operațiuni simple fără rețineri (ex. numerar casierie 5311 sau solduri de
                    început). Categorii filtrate pe rolurile persoanei.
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
                    <FormField id="m-cat" label="Cont / Categorie" required>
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
                    <FormField id="m-desc" label="Descriere">
                      <Input
                        id="m-desc"
                        value={miscare.descriere}
                        onChange={(e) =>
                          setMiscare((prev) => ({ ...prev, descriere: e.target.value }))
                        }
                      />
                    </FormField>
                    <Button type="submit" variant="outline" className="w-full">
                      Adaugă mișcare
                    </Button>
                  </form>
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>
        </aside>
      </div>
    </AppLayout>
  )
}
