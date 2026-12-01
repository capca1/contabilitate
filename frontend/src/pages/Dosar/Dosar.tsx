import { useState } from "react"
import { Head, Link, router, usePage } from "@inertiajs/react"
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Download,
  Mail,
  Upload,
} from "lucide-react"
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
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { AnafChip, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDateTime, fmtFileSize, fmtMoney } from "@/lib/format"
import type { SharedPageProps } from "@/types/inertia"

interface Props {
  luna_str: string
  eticheta: string
  anterioara: string
  urmatoare: string
  a: {
    complet: boolean
    lipsuri_deschise: number
    emise_nr: number
    primite_nr: number
    incarcate_nr: number
    lipsuri: {
      cheie: string
      titlu: string
      detaliu: string
      link: string
      justificata: boolean
      motiv: string
      gravitate: string
    }[]
    emise: {
      id: number
      numar_complet: string
      client: string
      total: string
      moneda: string
      emisa: boolean
      stare_anaf: string
    }[]
    primite: {
      id: number
      numar: string
      furnizor: string
      valoare_totala: string | null
      moneda: string
    }[]
    incarcate: {
      id: number
      tip_display: string
      nume: string
      descriere: string
      partener: string
      suma: string | null
    }[]
  }
  tipuri: [string, string][]
  setari: { email_contabil: string; dosar_trimitere_automata: boolean }
  trimite: { catre: string; mesaj: string }
  trimiteri: {
    id: number
    trimis_la: string
    catre: string
    nr_fisiere: number
    automat: boolean
    ok: boolean
    eroare: string
  }[]
  pachete: {
    id: number
    creat_la: string
    nr_fisiere: number
    dimensiune: number
    sursa: string
  }[]
}

export default function Dosar(props: Props) {
  const { firma } = usePage<SharedPageProps>().props
  const {
    luna_str,
    eticheta,
    anterioara,
    urmatoare,
    a,
    tipuri,
    setari: initialSetari,
    trimite: initialTrimite,
    trimiteri,
    pachete,
  } = props

  const [motive, setMotive] = useState<Record<string, string>>({})
  const [files, setFiles] = useState<FileList | null>(null)
  const [uploadForm, setUploadForm] = useState({
    tip: tipuri[0]?.[0] ?? "alt",
    partener: "",
    descriere: "",
    suma: "",
    data_document: "",
  })
  const [uploading, setUploading] = useState(false)
  const [setariForm, setSetariForm] = useState(initialSetari)
  const [trimiteForm, setTrimiteForm] = useState(initialTrimite)

  function handleUpload(e: React.FormEvent) {
    e.preventDefault()
    if (!files || files.length === 0) return
    const fd = new FormData()
    for (const f of Array.from(files)) {
      fd.append("fisiere", f)
    }
    fd.append("tip", uploadForm.tip)
    if (uploadForm.partener) fd.append("partener", uploadForm.partener)
    if (uploadForm.descriere) fd.append("descriere", uploadForm.descriere)
    if (uploadForm.suma) fd.append("suma", uploadForm.suma)
    if (uploadForm.data_document) fd.append("data_document", uploadForm.data_document)
    router.post(`/dosar/${luna_str}/incarca/`, fd, {
      forceFormData: true,
      onStart: () => setUploading(true),
      onFinish: () => {
        setUploading(false)
        setFiles(null)
      },
    })
  }

  return (
    <AppLayout>
      <Head title={`Dosar contabil ${eticheta} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Documente" },
          { label: firma?.denumire ?? "" },
        ]}
        title={`Dosar contabil — ${eticheta}`}
        subtitle="Documentele lunii, pregătite pentru contabil. Aplicația arată ce lipsește și trimite pachetul când e complet."
        actions={
          <>
            <Button variant="outline" asChild aria-label="Luna anterioară">
              <Link href={`/dosar/${anterioara}/`}>
                <ArrowLeft className="size-4" />
                {anterioara}
              </Link>
            </Button>
            <Button variant="outline" asChild aria-label="Luna următoare">
              <Link href={`/dosar/${urmatoare}/`}>
                {urmatoare}
                <ArrowRight className="size-4" />
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href="/dosar/recurente/">Documente recurente</Link>
            </Button>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Facturi emise" value={a.emise_nr} description="incluse automat" />
        <KpiCard label="Facturi primite" value={a.primite_nr} description="din e-Factura" />
        <KpiCard
          label="Documente încărcate"
          value={a.incarcate_nr}
          description="extrase, chitanțe, contracte"
        />
        <KpiCard
          label="Lipsuri deschise"
          value={a.lipsuri_deschise}
          tone={a.complet ? "ok" : "bad"}
          description={a.complet ? "Dosarul este complet" : "de rezolvat sau justificat"}
        />
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between border-b py-4">
          <CardTitle className="text-base">Ce lipsește</CardTitle>
          {a.complet ? (
            <StatusBadge tone="ok">Complet</StatusBadge>
          ) : (
            <StatusBadge tone="warn">Incomplet</StatusBadge>
          )}
        </CardHeader>
        <CardContent className="pt-4 space-y-2.5">
          {a.lipsuri.length > 0 ? (
            a.lipsuri.map((l) => (
              <Alert
                key={l.cheie}
                className={
                  l.justificata
                    ? "border-emerald-200 bg-emerald-50/70 dark:border-emerald-800/60 dark:bg-emerald-950/40"
                    : l.gravitate === "atentie"
                      ? "border-amber-200 bg-amber-50/70 dark:border-amber-800/60 dark:bg-amber-950/40"
                      : "border-red-200 bg-red-50/70 dark:border-red-800/60 dark:bg-red-950/40"
                }
              >
                <div className="flex flex-1 flex-wrap items-center justify-between gap-3">
                  <div className="space-y-0.5 text-sm">
                    <div className="font-semibold">{l.titlu}</div>
                    <div>
                      {l.detaliu}{" "}
                      {l.link && (
                        <Link href={l.link} className="text-primary underline">
                          Vezi plățile →
                        </Link>
                      )}
                    </div>
                    {l.justificata && (
                      <div className="text-xs italic">Justificat: {l.motiv}</div>
                    )}
                  </div>
                  {l.justificata ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        router.post(`/dosar/${luna_str}/anuleaza-justificare/`, {
                          cheie: l.cheie,
                        })
                      }
                    >
                      Anulează justificarea
                    </Button>
                  ) : (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault()
                        router.post(`/dosar/${luna_str}/justifica/`, {
                          cheie: l.cheie,
                          motiv: motive[l.cheie] || "",
                        })
                      }}
                      className="flex flex-wrap items-center gap-2"
                    >
                      <Input
                        value={motive[l.cheie] || ""}
                        onChange={(e) =>
                          setMotive((prev) => ({ ...prev, [l.cheie]: e.target.value }))
                        }
                        placeholder="Motiv (ex. nu există document)"
                        required
                        aria-label="Motiv"
                        className="h-8 w-[240px] bg-card"
                      />
                      <Button type="submit" variant="outline" size="sm">
                        Justifică
                      </Button>
                    </form>
                  )}
                </div>
              </Alert>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">
              Nu există lipsuri pentru această lună.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Încarcă documente</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleUpload} className="space-y-4">
            <FormField
              id="fisiere"
              label="Fișiere (PDF, imagini, Excel — se pot alege mai multe)"
              required
            >
              <Input
                id="fisiere"
                type="file"
                multiple
                required
                className="cursor-pointer"
                onChange={(e) => setFiles(e.target.files)}
              />
            </FormField>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <FormField id="u-tip" label="Tip document" required>
                <Select
                  value={uploadForm.tip}
                  onValueChange={(v) => setUploadForm((prev) => ({ ...prev, tip: v }))}
                >
                  <SelectTrigger id="u-tip">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {tipuri.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="u-partener" label="Partener">
                <Input
                  id="u-partener"
                  value={uploadForm.partener}
                  onChange={(e) =>
                    setUploadForm((prev) => ({ ...prev, partener: e.target.value }))
                  }
                />
              </FormField>

              <FormField id="u-descriere" label="Descriere">
                <Input
                  id="u-descriere"
                  value={uploadForm.descriere}
                  onChange={(e) =>
                    setUploadForm((prev) => ({ ...prev, descriere: e.target.value }))
                  }
                />
              </FormField>

              <FormField id="u-suma" label="Sumă">
                <Input
                  id="u-suma"
                  type="text"
                  inputMode="decimal"
                  value={uploadForm.suma}
                  onChange={(e) => setUploadForm((prev) => ({ ...prev, suma: e.target.value }))}
                />
              </FormField>

              <FormField id="u-data" label="Data documentului">
                <Input
                  id="u-data"
                  type="date"
                  value={uploadForm.data_document}
                  onChange={(e) =>
                    setUploadForm((prev) => ({ ...prev, data_document: e.target.value }))
                  }
                />
              </FormField>
            </div>

            <Button type="submit" disabled={uploading || !files || files.length === 0}>
              <Upload className="size-4" />
              {uploading ? "Se încarcă…" : "Încarcă în dosar"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader className="border-b py-4">
          <CardTitle className="text-base">Conținutul dosarului</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Categorie</TableHead>
                <TableHead>Document</TableHead>
                <TableHead>Partener</TableHead>
                <TableHead className="text-right">Sumă</TableHead>
                <TableHead className="px-5">Stare</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {a.emise.map((f) => (
                <TableRow key={`e-${f.id}`}>
                  <TableCell className="px-5">Factură emisă</TableCell>
                  <TableCell>
                    <Link
                      href={`/facturi/${f.id}/`}
                      className="font-semibold text-primary hover:underline"
                    >
                      {f.numar_complet}
                    </Link>
                  </TableCell>
                  <TableCell>{f.client}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {fmtMoney(f.total, f.moneda)}
                  </TableCell>
                  <TableCell className="px-5">
                    <AnafChip emisa={f.emisa} stare_anaf={f.stare_anaf} />
                  </TableCell>
                </TableRow>
              ))}
              {a.primite.map((d) => (
                <TableRow key={`p-${d.id}`}>
                  <TableCell className="px-5">Factură primită</TableCell>
                  <TableCell>
                    <Link
                      href={`/anaf/documente/${d.id}/`}
                      className="font-semibold text-primary hover:underline"
                    >
                      {d.numar}
                    </Link>
                  </TableCell>
                  <TableCell>{d.furnizor}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {d.valoare_totala !== null ? fmtMoney(d.valoare_totala, d.moneda) : ""}
                  </TableCell>
                  <TableCell className="px-5">
                    <StatusBadge tone="info">e-Factura</StatusBadge>
                  </TableCell>
                </TableRow>
              ))}
              {a.incarcate.map((d) => (
                <TableRow key={`i-${d.id}`}>
                  <TableCell className="px-5">{d.tip_display}</TableCell>
                  <TableCell>
                    <a
                      href={`/dosar/document/${d.id}/descarca/`}
                      className="font-semibold text-primary hover:underline"
                    >
                      {d.nume}
                    </a>
                    {d.descriere && (
                      <div className="text-xs text-muted-foreground">{d.descriere}</div>
                    )}
                  </TableCell>
                  <TableCell>{d.partener}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {d.suma !== null ? fmtMoney(d.suma) : ""}
                  </TableCell>
                  <TableCell className="px-5">
                    <ConfirmButton
                      label="Șterge"
                      title="Ștergi documentul?"
                      description="Fișierul va fi eliminat din dosarul acestei luni."
                      confirmLabel="Șterge"
                      destructive
                      variant="outline"
                      size="sm"
                      onConfirm={() => router.post(`/dosar/document/${d.id}/sterge/`)}
                    />
                  </TableCell>
                </TableRow>
              ))}
              {a.emise.length === 0 && a.primite.length === 0 && a.incarcate.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="px-5 py-8 text-center text-muted-foreground">
                    Dosarul este gol.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2 items-start">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Trimitere automată</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              După încheierea lunii, aplicația verifică zilnic dosarul. Când nu mai lipsește nimic
              (lipsurile justificate nu contează), îl grupează și îl trimite singură contabilului, o
              singură dată pe lună.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                router.post(`/dosar/${luna_str}/setari/`, setariForm)
              }}
              className="space-y-4"
            >
              <FormField id="s-email" label="E-mail contabil">
                <Input
                  id="s-email"
                  type="email"
                  value={setariForm.email_contabil}
                  onChange={(e) =>
                    setSetariForm((prev) => ({ ...prev, email_contabil: e.target.value }))
                  }
                />
              </FormField>

              <div className="flex items-center gap-2">
                <Checkbox
                  id="s-auto"
                  checked={setariForm.dosar_trimitere_automata}
                  onCheckedChange={(c) =>
                    setSetariForm((prev) => ({
                      ...prev,
                      dosar_trimitere_automata: c === true,
                    }))
                  }
                />
                <Label htmlFor="s-auto" className="cursor-pointer font-normal text-sm">
                  Trimite automat dosarul lunar, când luna s-a încheiat și dosarul e complet
                </Label>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit">Salvează setările</Button>
                {firma?.dosar_trimitere_automata ? (
                  <StatusBadge tone="ok">Trimitere automată activă</StatusBadge>
                ) : (
                  <StatusBadge tone="mute">Dezactivată</StatusBadge>
                )}
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Trimite contabilului acum</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              ZIP cu foldere pe categorii, <code className="px-1 py-0.5 bg-muted rounded">00_Index.csv</code> și{" "}
              <code className="px-1 py-0.5 bg-muted rounded">00_Lipsuri.txt</code>.
            </p>

            {a.lipsuri_deschise > 0 && (
              <Alert className="border-amber-200 bg-amber-50/70 dark:border-amber-800/60 dark:bg-amber-950/40">
                <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
                <AlertDescription>
                  Mai sunt {a.lipsuri_deschise} lipsuri deschise; vor fi menționate în e-mail și în
                  pachet.
                </AlertDescription>
              </Alert>
            )}

            <div className="space-y-3">
              <FormField id="t-catre" label="E-mail contabil" required>
                <Input
                  id="t-catre"
                  type="email"
                  value={trimiteForm.catre}
                  onChange={(e) =>
                    setTrimiteForm((prev) => ({ ...prev, catre: e.target.value }))
                  }
                  required
                />
              </FormField>
              <FormField id="t-mesaj" label="Mesaj (opțional)">
                <Textarea
                  id="t-mesaj"
                  rows={2}
                  value={trimiteForm.mesaj}
                  onChange={(e) =>
                    setTrimiteForm((prev) => ({ ...prev, mesaj: e.target.value }))
                  }
                />
              </FormField>
              <div className="flex flex-wrap gap-2">
                <ConfirmButton
                  label={
                    <>
                      <Mail className="size-4" />
                      Trimite pe e-mail
                    </>
                  }
                  title={`Trimiți dosarul ${eticheta} pe e-mail?`}
                  description={`Pachetul va fi trimis către ${trimiteForm.catre || "(adresa necompletată)"}.`}
                  confirmLabel="Trimite"
                  variant="default"
                  onConfirm={() => router.post(`/dosar/${luna_str}/trimite/`, trimiteForm)}
                />
                <Button variant="outline" asChild>
                  <a href={`/dosar/${luna_str}/zip/`}>
                    <Download className="size-4" />
                    Descarcă ZIP
                  </a>
                </Button>
              </div>
            </div>

            {trimiteri.length > 0 && (
              <div className="space-y-1.5 pt-2 border-t text-xs">
                <div className="text-muted-foreground font-medium">Trimiteri anterioare:</div>
                {trimiteri.map((t) => (
                  <div key={t.id} className="space-y-0.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-muted-foreground">
                        {fmtDateTime(t.trimis_la)} · {t.catre} · {t.nr_fisiere} fișiere
                        {t.automat ? " · automat" : ""}
                      </span>
                      <StatusBadge tone={t.ok ? "ok" : "bad"}>
                        {t.ok ? "trimis" : "eșuat"}
                      </StatusBadge>
                    </div>
                    {t.eroare && <div className="text-destructive">{t.eroare}</div>}
                  </div>
                ))}
              </div>
            )}

            {pachete.length > 0 && (
              <div className="space-y-1.5 pt-2 border-t text-xs">
                <div className="text-muted-foreground font-medium">
                  Copii păstrate pe server (
                  <Link href="/dosar/arhiva/" className="text-primary underline">
                    toată arhiva
                  </Link>
                  ):
                </div>
                {pachete.map((p) => (
                  <div key={p.id} className="flex flex-wrap items-center justify-between gap-2">
                    <a
                      href={`/dosar/arhiva/${p.id}/`}
                      className="text-primary hover:underline"
                    >
                      {fmtDateTime(p.creat_la)} · {p.nr_fisiere} fișiere ·{" "}
                      {fmtFileSize(p.dimensiune)}
                    </a>
                    <span className="text-muted-foreground">{p.sursa}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </AppLayout>
  )
}
