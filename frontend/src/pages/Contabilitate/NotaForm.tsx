import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Plus, Trash2 } from "lucide-react"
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
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney, parseNumber } from "@/lib/format"

interface LineDraft {
  cont_debit: string
  cont_credit: string
  suma: string
  explicatie: string
}

interface Props {
  conturi: { id: string; cod: string; denumire: string; label: string }[]
  initial: { data: string; nr_document: string; explicatie: string }
  initialLines: LineDraft[]
  error: string
}

export default function NotaForm({ conturi, initial, initialLines, error }: Props) {
  const [data, setData] = useState(initial.data)
  const [nrDoc, setNrDoc] = useState(initial.nr_document)
  const [explicatie, setExplicatie] = useState(initial.explicatie)
  const [linii, setLinii] = useState<LineDraft[]>(
    initialLines.length > 0
      ? initialLines
      : [{ cont_debit: "", cont_credit: "", suma: "", explicatie: "" }]
  )
  const [saving, setSaving] = useState(false)

  const totalNota = linii.reduce((acc, l) => acc + parseNumber(l.suma), 0)

  function addLine() {
    setLinii((prev) => [...prev, { cont_debit: "", cont_credit: "", suma: "", explicatie: "" }])
  }

  function updateLine(idx: number, patch: Partial<LineDraft>) {
    setLinii((prev) => prev.map((l, i) => (i === idx ? { ...l, ...patch } : l)))
  }

  function removeLine(idx: number) {
    setLinii((prev) => prev.filter((_, i) => i !== idx))
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true)
    router.post(
      "/contabilitate/note/noua/",
      { data, nr_document: nrDoc, explicatie, linii } as never,
      { onFinish: () => setSaving(false) }
    )
  }

  return (
    <AppLayout>
      <Head title="Notă contabilă nouă · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Note contabile", href: "/contabilitate/note/" },
          { label: "Notă nouă" },
        ]}
        title="Notă contabilă manuală"
        subtitle="Fiecare linie reprezintă un articol Debit = Credit, garantând echilibrul automat al notei."
      />

      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card>
          <CardContent className="pt-6 grid gap-4 sm:grid-cols-3">
            <FormField id="nc-data" label="Dată notă" required>
              <Input
                id="nc-data"
                type="date"
                value={data}
                onChange={(e) => setData(e.target.value)}
                required
              />
            </FormField>
            <FormField id="nc-doc" label="Nr. document justificativ">
              <Input
                id="nc-doc"
                value={nrDoc}
                onChange={(e) => setNrDoc(e.target.value)}
                placeholder="ex. NC-1 / Chit. 12"
              />
            </FormField>
            <FormField id="nc-exp" label="Explicație generală" required>
              <Input
                id="nc-exp"
                value={explicatie}
                onChange={(e) => setExplicatie(e.target.value)}
                placeholder="ex. Regularizare / ajustare contabilă"
                required
              />
            </FormField>
          </CardContent>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-base">Articole contabile</CardTitle>
            <Button type="button" variant="outline" size="sm" onClick={addLine}>
              <Plus className="size-4" />
              Adaugă linie
            </Button>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Cont Debitor</TableHead>
                  <TableHead>Cont Creditor</TableHead>
                  <TableHead className="w-36">Sumă (RON)</TableHead>
                  <TableHead>Explicație linie</TableHead>
                  <TableHead className="w-12" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {linii.map((l, idx) => (
                  <TableRow key={idx}>
                    <TableCell>
                      <Select
                        value={l.cont_debit || "__none__"}
                        onValueChange={(v) =>
                          updateLine(idx, { cont_debit: v === "__none__" ? "" : v })
                        }
                      >
                        <SelectTrigger>
                          <SelectValue placeholder="Cont Debit…" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="__none__">— Alege Debit —</SelectItem>
                          {conturi.map((c) => (
                            <SelectItem key={c.id} value={c.id}>
                              {c.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </TableCell>
                    <TableCell>
                      <Select
                        value={l.cont_credit || "__none__"}
                        onValueChange={(v) =>
                          updateLine(idx, { cont_credit: v === "__none__" ? "" : v })
                        }
                      >
                        <SelectTrigger>
                          <SelectValue placeholder="Cont Credit…" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="__none__">— Alege Credit —</SelectItem>
                          {conturi.map((c) => (
                            <SelectItem key={c.id} value={c.id}>
                              {c.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </TableCell>
                    <TableCell>
                      <Input
                        inputMode="decimal"
                        value={l.suma}
                        onChange={(e) => updateLine(idx, { suma: e.target.value })}
                        placeholder="0.00"
                      />
                    </TableCell>
                    <TableCell>
                      <Input
                        value={l.explicatie}
                        onChange={(e) => updateLine(idx, { explicatie: e.target.value })}
                        placeholder="opțional"
                      />
                    </TableCell>
                    <TableCell>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        disabled={linii.length <= 1}
                        onClick={() => removeLine(idx)}
                      >
                        <Trash2 className="size-4 text-muted-foreground" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <div className="flex justify-end border-t px-6 py-3 text-sm bg-muted/30">
              <span className="text-muted-foreground mr-2">Total notă (D = C):</span>
              <span className="font-bold text-primary">{fmtMoney(totalNota)}</span>
            </div>
          </CardContent>
        </Card>

        <div className="flex justify-end gap-2">
          <Button variant="outline" asChild>
            <Link href="/contabilitate/note/">Anulează</Link>
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? "Se salvează…" : "Înregistrează nota"}
          </Button>
        </div>
      </form>
    </AppLayout>
  )
}
