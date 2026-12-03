import { useMemo, useState } from "react"
import { Head, router } from "@inertiajs/react"
import { Download, Plus, Save, Trash2, Upload } from "lucide-react"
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
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney, parseNumber } from "@/lib/format"

interface RandSI {
  cont_id: number
  cod: string
  denumire: string
  tip: string
  debit: string
  credit: string
  observatii: string
}

interface Props {
  dataRef: string
  dateExistente: string[]
  randuri: RandSI[]
  conturi: { id: number; cod: string; denumire: string; tip: string }[]
  totalDebit: string
  totalCredit: string
  diferenta: string
  echilibrat: boolean
}

export default function SolduriInitiale({
  dataRef,
  dateExistente,
  randuri: initialRanduri,
  conturi,
}: Props) {
  const [data, setData] = useState(dataRef)
  const [randuri, setRanduri] = useState<RandSI[]>(initialRanduri)
  const [addContId, setAddContId] = useState(String(conturi[0]?.id || ""))
  const [saving, setSaving] = useState(false)
  const [csvOpen, setCsvOpen] = useState(false)
  const [csvFile, setCsvFile] = useState<File | null>(null)

  const totals = useMemo(() => {
    let d = 0
    let c = 0
    for (const r of randuri) {
      d += parseNumber(r.debit)
      c += parseNumber(r.credit)
    }
    return { debit: d, credit: c, diff: d - c, ok: Math.abs(d - c) <= 0.01 }
  }, [randuri])

  function addCont() {
    const cObj = conturi.find((x) => String(x.id) === addContId)
    if (!cObj) return
    if (randuri.some((r) => r.cont_id === cObj.id)) return
    setRanduri((prev) => [
      ...prev,
      {
        cont_id: cObj.id,
        cod: cObj.cod,
        denumire: cObj.denumire,
        tip: cObj.tip,
        debit: "0.00",
        credit: "0.00",
        observatii: "",
      },
    ])
  }

  function updateRand(idx: number, patch: Partial<RandSI>) {
    setRanduri((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)))
  }

  function removeRand(idx: number) {
    setRanduri((prev) => prev.filter((_, i) => i !== idx))
  }

  function saveAll() {
    setSaving(true)
    router.post(
      "/contabilitate/solduri-initiale/",
      { data, randuri } as never,
      { onFinish: () => setSaving(false) }
    )
  }

  function submitCsv(e: React.FormEvent) {
    e.preventDefault()
    if (!csvFile) return
    const fd = new FormData()
    fd.append("data", data)
    fd.append("fisier", csvFile)
    router.post("/contabilitate/solduri-initiale/import-csv/", fd, {
      forceFormData: true,
      onSuccess: () => {
        setCsvOpen(false)
        setCsvFile(null)
      },
    })
  }

  return (
    <AppLayout>
      <Head title="Solduri inițiale · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Contabilitate" }, { label: "Solduri inițiale" }]}
        title="Solduri inițiale (preluare balanță)"
        subtitle="Introdu soldurile de deschidere ale conturilor la începutul anului sau la preluarea evidenței în aplicație."
        actions={
          <>
            <Button variant="outline" asChild>
              <a href={`/contabilitate/solduri-initiale/model.xlsx?data=${data}`}>
                <Download className="size-4" />
                Model Excel (.xlsx)
              </a>
            </Button>
            <Dialog open={csvOpen} onOpenChange={setCsvOpen}>
              <DialogTrigger asChild>
                <Button variant="outline">
                  <Upload className="size-4" />
                  Import Excel / CSV
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Import solduri inițiale din Excel (.xlsx) sau CSV</DialogTitle>
                </DialogHeader>
                <form onSubmit={submitCsv} className="space-y-4">
                  <p className="text-xs text-muted-foreground">
                    Poți încărca direct <strong>Modelul Excel (.xlsx)</strong> completat (inclusiv
                    analitice noi de forma <code>5121.BT</code>) sau un fișier CSV cu coloanele{" "}
                    <code>cont;debit;credit;observatii</code>. Conturile cu 0.00 sunt sărite automat.
                  </p>
                  <Input
                    type="file"
                    accept=".xlsx,.xlsm,.csv,.txt"
                    onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
                    required
                  />
                  <DialogFooter>
                    <Button type="button" variant="outline" onClick={() => setCsvOpen(false)}>
                      Anulează
                    </Button>
                    <Button type="submit">Importă</Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
            <Button onClick={saveAll} disabled={saving}>
              <Save className="size-4" />
              {saving ? "Se salvează…" : "Salvează soldurile"}
            </Button>
          </>
        }
      />

      <div className="flex flex-wrap items-end gap-4">
        <FormField id="si-data" label="Dată preluare solduri">
          <Input
            id="si-data"
            type="date"
            value={data}
            onChange={(e) => {
              setData(e.target.value)
              router.get(
                "/contabilitate/solduri-initiale/",
                { data: e.target.value },
                { preserveState: false }
              )
            }}
          />
        </FormField>
        {dateExistente.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pb-1 text-xs text-muted-foreground">
            <span>Date salvate:</span>
            {dateExistente.map((d) => (
              <Button
                key={d}
                type="button"
                size="sm"
                variant={d === data ? "default" : "outline"}
                onClick={() =>
                  router.get("/contabilitate/solduri-initiale/", { data: d })
                }
              >
                {d}
              </Button>
            ))}
          </div>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total Sold Inițial Debitor" value={fmtMoney(totals.debit)} />
        <KpiCard label="Total Sold Inițial Creditor" value={fmtMoney(totals.credit)} />
        <KpiCard
          label="Diferență (Debit − Credit)"
          value={fmtMoney(totals.diff)}
          tone={totals.ok ? "ok" : "bad"}
          description={totals.ok ? "Balanța de preluare este echilibrată" : "Verifică sumele D/C"}
        />
      </div>

      {!totals.ok && (
        <Alert className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertDescription className="text-current text-xs">
            <strong>Atenție:</strong> Totalul debitor trebuie să fie egal cu totalul creditor (
            diferență curentă: {fmtMoney(totals.diff)}) pentru ca balanța de verificare să fie
            echilibrată.
          </AlertDescription>
        </Alert>
      )}

      <Card className="overflow-hidden">
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 border-b py-4">
          <CardTitle className="text-base">Conturi preluate ({randuri.length})</CardTitle>
          <div className="flex items-center gap-2">
            <Select value={addContId} onValueChange={setAddContId}>
              <SelectTrigger className="w-[320px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {conturi.map((c) => (
                  <SelectItem key={c.id} value={String(c.id)}>
                    {c.cod} — {c.denumire}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button type="button" variant="outline" onClick={addCont}>
              <Plus className="size-4" />
              Adaugă cont
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-28">Cont</TableHead>
                <TableHead>Denumire</TableHead>
                <TableHead className="w-36 text-right">Sold Debitor</TableHead>
                <TableHead className="w-36 text-right">Sold Creditor</TableHead>
                <TableHead>Observații</TableHead>
                <TableHead className="w-12" />
              </TableRow>
            </TableHeader>
            <TableBody>
              {randuri.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-sm text-muted-foreground">
                    Niciun sold inițial introdus pentru această dată. Alege un cont mai sus sau
                    importă un CSV.
                  </TableCell>
                </TableRow>
              ) : (
                randuri.map((r, idx) => (
                  <TableRow key={r.cont_id}>
                    <TableCell className="font-mono font-semibold">
                      {r.cod}
                      <StatusBadge tone="mute" dot={false} className="ml-1.5 text-[10px]">
                        {r.tip}
                      </StatusBadge>
                    </TableCell>
                    <TableCell className="text-sm">{r.denumire}</TableCell>
                    <TableCell>
                      <Input
                        inputMode="decimal"
                        className="text-right font-mono h-8"
                        value={r.debit}
                        onChange={(e) => updateRand(idx, { debit: e.target.value })}
                      />
                    </TableCell>
                    <TableCell>
                      <Input
                        inputMode="decimal"
                        className="text-right font-mono h-8"
                        value={r.credit}
                        onChange={(e) => updateRand(idx, { credit: e.target.value })}
                      />
                    </TableCell>
                    <TableCell>
                      <Input
                        className="h-8"
                        value={r.observatii}
                        onChange={(e) => updateRand(idx, { observatii: e.target.value })}
                        placeholder="opțional"
                      />
                    </TableCell>
                    <TableCell>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => removeRand(idx)}
                      >
                        <Trash2 className="size-4 text-muted-foreground" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
