import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface Props {
  imp: { id: number; nume_original: string }
  tabel: { format: string; nr_randuri: number; antet: string[] }
  preview: string[][]
  conturi: { id: string; label: string }[]
  iban_gasit: string
  cont_id: string
  banci: [string, string][]
  campuri: { cheie: string; eticheta: string; obligatoriu: boolean; ales: string }[]
  coloane: { idx: string; nume: string }[]
  din_fisier: { iban: string; n: number; existent: boolean }[]
  nou: { banca: string; iban: string; moneda: string; denumire: string }
  normalizate:
    | {
        data: string
        descriere: string
        contrapartida: string
        suma: string
        moneda: string
        sold: string | null
      }[]
    | null
  nr_valide: number
  nr_sarite: number
}

export default function Mapare(props: Props) {
  const {
    imp,
    tabel,
    preview,
    conturi,
    iban_gasit,
    cont_id: initialContId,
    banci,
    campuri,
    coloane,
    din_fisier,
    nou: initialNou,
    normalizate,
    nr_valide,
    nr_sarite,
  } = props

  const [contId, setContId] = useState(initialContId)
  const [nou, setNou] = useState(initialNou)
  const [cols, setCols] = useState<Record<string, string>>(() =>
    Object.fromEntries(campuri.map((c) => [c.cheie, c.ales]))
  )

  function submitAction(actiune: "previzualizeaza" | "importa") {
    const payload: Record<string, string> = {
      cont: contId,
      nou_banca: nou.banca,
      nou_iban: nou.iban,
      nou_moneda: nou.moneda,
      nou_denumire: nou.denumire,
      actiune,
    }
    for (const [k, v] of Object.entries(cols)) {
      if (v) payload[`col_${k}`] = v
    }
    router.post(`/banca/import/${imp.id}/`, payload)
  }

  return (
    <AppLayout>
      <Head title="Mapare extras · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Extrase bancare", href: "/banca/" },
          { label: "Import" },
        ]}
        title={`Importă ${imp.nume_original}`}
        subtitle={`${tabel.format} · ${tabel.nr_randuri} rânduri de date. Verifică maparea coloanelor; la următorul import se reține pentru cont.`}
      />

      <Card className="overflow-hidden">
        <CardHeader className="border-b py-4">
          <CardTitle className="text-base">Previzualizare fișier</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                {tabel.antet.map((a, idx) => (
                  <TableHead key={idx} className="whitespace-nowrap">
                    {a}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {preview.map((r, rIdx) => (
                <TableRow key={rIdx}>
                  {r.map((c, cIdx) => (
                    <TableCell key={cIdx} className="text-xs">
                      {c}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Contul bancar</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {din_fisier.length > 0 ? (
              <Alert className="border-blue-200 bg-blue-50/70 dark:border-blue-800/60 dark:bg-blue-950/40">
                <AlertDescription className="space-y-1">
                  <div className="font-semibold">Fișierul indică contul pe fiecare rând:</div>
                  {din_fisier.map((d) => (
                    <div key={d.iban} className="font-mono text-xs flex flex-wrap items-center gap-2">
                      <span>
                        {d.iban} — {d.n} tranzacții
                      </span>
                      {d.existent ? (
                        <StatusBadge tone="ok">cont existent</StatusBadge>
                      ) : (
                        <StatusBadge tone="warn">cont nou, se creează</StatusBadge>
                      )}
                    </div>
                  ))}
                </AlertDescription>
              </Alert>
            ) : (
              iban_gasit && (
                <Alert className="border-blue-200 bg-blue-50/70 dark:border-blue-800/60 dark:bg-blue-950/40">
                  <AlertDescription>
                    IBAN găsit în fișier: <strong className="font-mono">{iban_gasit}</strong>
                  </AlertDescription>
                </Alert>
              )
            )}

            <FormField id="cont" label="Cont" className="max-w-[460px]">
              <Select
                value={contId || "__none__"}
                onValueChange={(v) => setContId(v === "__none__" ? "" : v)}
              >
                <SelectTrigger id="cont">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__none__">— alege —</SelectItem>
                  {din_fisier.length > 0 && (
                    <SelectItem value="auto">Din fișier (după IBAN, pe fiecare rând)</SelectItem>
                  )}
                  {conturi.map((c) => (
                    <SelectItem key={c.id} value={c.id}>
                      {c.label}
                    </SelectItem>
                  ))}
                  <SelectItem value="nou">+ Cont nou…</SelectItem>
                </SelectContent>
              </Select>
            </FormField>

            {contId === "nou" && (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 pt-1">
                <FormField id="nb" label="Bancă">
                  <Select
                    value={nou.banca}
                    onValueChange={(v) => setNou((prev) => ({ ...prev, banca: v }))}
                  >
                    <SelectTrigger id="nb">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {banci.map(([k, v]) => (
                        <SelectItem key={k} value={k}>
                          {v}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
                <FormField id="ni" label="IBAN">
                  <Input
                    id="ni"
                    value={nou.iban}
                    onChange={(e) => setNou((prev) => ({ ...prev, iban: e.target.value }))}
                  />
                </FormField>
                <FormField id="nm" label="Monedă">
                  <Input
                    id="nm"
                    maxLength={3}
                    value={nou.moneda}
                    onChange={(e) =>
                      setNou((prev) => ({ ...prev, moneda: e.target.value.toUpperCase() }))
                    }
                  />
                </FormField>
                <FormField id="nd" label="Denumire (opțional)">
                  <Input
                    id="nd"
                    value={nou.denumire}
                    onChange={(e) => setNou((prev) => ({ ...prev, denumire: e.target.value }))}
                  />
                </FormField>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base">Maparea coloanelor</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-xs text-muted-foreground">
              Pentru sumă alege fie „Sumă (cu semn)”, fie perechea „Debit” + „Credit”. Câmpurile cu
              * sunt obligatorii.
            </p>
            <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
              {campuri.map((c) => (
                <FormField
                  key={c.cheie}
                  id={`col_${c.cheie}`}
                  label={c.eticheta}
                  required={c.obligatoriu}
                >
                  <Select
                    value={cols[c.cheie] || "__none__"}
                    onValueChange={(v) =>
                      setCols((prev) => ({ ...prev, [c.cheie]: v === "__none__" ? "" : v }))
                    }
                  >
                    <SelectTrigger id={`col_${c.cheie}`}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none__">— nu există —</SelectItem>
                      {coloane.map((col) => (
                        <SelectItem key={col.idx} value={col.idx}>
                          {col.nume}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
              ))}
            </div>
          </CardContent>
        </Card>

        {normalizate && (
          <Card className="overflow-hidden">
            <CardHeader className="flex-row items-center justify-between border-b py-4">
              <CardTitle className="text-base">Rezultat previzualizat</CardTitle>
              <span className="text-sm text-muted-foreground">
                {nr_valide} tranzacții valide
                {nr_sarite > 0 ? ` · ${nr_sarite} rânduri sărite` : ""}
              </span>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-5">Data</TableHead>
                    <TableHead>Descriere</TableHead>
                    <TableHead>Contraparte</TableHead>
                    <TableHead className="text-right">Sumă</TableHead>
                    <TableHead className="px-5 text-right">Sold</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {normalizate.map((t, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="px-5 whitespace-nowrap">
                        {fmtDate(t.data)}
                      </TableCell>
                      <TableCell>{t.descriere.slice(0, 80)}</TableCell>
                      <TableCell>{t.contrapartida}</TableCell>
                      <TableCell
                        className={`text-right font-semibold whitespace-nowrap ${
                          Number(t.suma) > 0 ? "text-emerald-700 dark:text-emerald-400" : ""
                        }`}
                      >
                        {fmtMoney(t.suma, t.moneda)}
                      </TableCell>
                      <TableCell className="px-5 text-right">
                        {t.sold !== null ? fmtMoney(t.sold) : ""}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        )}

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => submitAction("previzualizeaza")}
          >
            Previzualizează rezultatul
          </Button>
          {normalizate && (
            <ConfirmButton
              label={`Importă ${nr_valide} tranzacții`}
              title={`Imporți ${nr_valide} tranzacții?`}
              description="Tranzacțiile vor fi adăugate în registrul firmei și clasificate automat."
              confirmLabel="Importă"
              variant="default"
              onConfirm={() => submitAction("importa")}
            />
          )}
          <Button variant="ghost" asChild>
            <Link href="/banca/">Anulează</Link>
          </Button>
        </div>
      </div>
    </AppLayout>
  )
}
