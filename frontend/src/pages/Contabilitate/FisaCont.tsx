import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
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
import { fmtDate, fmtMoney } from "@/lib/format"

interface Props {
  cont: {
    id: number
    cod: string
    denumire: string
    tip: string
    tip_display: string
  }
  conturi: { cod: string; label: string }[]
  dataStart: string
  dataEnd: string
  soldInitial: string
  rulajDebit: string
  rulajCredit: string
  soldFinal: string
  miscari: {
    id: number
    nota_id: number
    numar: number
    data: string
    nr_document: string
    explicatie: string
    corespondent_cod: string
    corespondent_denumire: string
    debit: string
    credit: string
    sold: string
  }[]
}

export default function FisaCont({
  cont,
  conturi,
  dataStart,
  dataEnd,
  soldInitial,
  rulajDebit,
  rulajCredit,
  soldFinal,
  miscari,
}: Props) {
  const [cod, setCod] = useState(cont.cod)
  const [start, setStart] = useState(dataStart)
  const [end, setEnd] = useState(dataEnd)

  function apply(nextCod: string, nextStart: string, nextEnd: string) {
    router.get(
      `/contabilitate/fisa/${encodeURIComponent(nextCod)}/`,
      { start: nextStart, end: nextEnd },
      { preserveState: false }
    )
  }

  return (
    <AppLayout>
      <Head title={`Fișă cont ${cont.cod} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Balanță", href: "/contabilitate/balanta/" },
          { label: `Fișă cont ${cont.cod}` },
        ]}
        title={`${cont.cod} — ${cont.denumire}`}
        subtitle={`Fișă analitică / sintetică de cont · Tip: ${cont.tip_display}`}
        actions={
          <Button variant="outline" asChild>
            <Link href="/contabilitate/balanta/">Înapoi la balanță</Link>
          </Button>
        }
      />

      <div className="flex flex-wrap items-end gap-3">
        <FormField id="f-cont" label="Cont contabil" className="w-80">
          <Select
            value={cod}
            onValueChange={(v) => {
              setCod(v)
              apply(v, start, end)
            }}
          >
            <SelectTrigger id="f-cont">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {conturi.map((c) => (
                <SelectItem key={c.cod} value={c.cod}>
                  {c.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>

        <FormField id="f-start" label="De la">
          <Input
            id="f-start"
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </FormField>
        <FormField id="f-end" label="Până la">
          <Input
            id="f-end"
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </FormField>
        <Button type="button" variant="outline" onClick={() => apply(cod, start, end)}>
          Afișează
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Sold inițial interval (D − C)" value={fmtMoney(soldInitial)} />
        <KpiCard label="Rulaj Debitor" value={fmtMoney(rulajDebit)} />
        <KpiCard label="Rulaj Creditor" value={fmtMoney(rulajCredit)} />
        <KpiCard
          label="Sold final (D − C)"
          value={fmtMoney(soldFinal)}
          tone={Number(soldFinal) === 0 ? "ok" : "accent"}
        />
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-24">NC</TableHead>
                <TableHead className="w-28">Dată</TableHead>
                <TableHead>Corespondent</TableHead>
                <TableHead>Explicație / Document</TableHead>
                <TableHead className="text-right w-32">Debit</TableHead>
                <TableHead className="text-right w-32">Credit</TableHead>
                <TableHead className="text-right w-32">Sold (D − C)</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {miscari.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} className="py-10 text-center text-sm text-muted-foreground">
                    Nu există mișcări pentru contul {cont.cod} în intervalul selectat.
                  </TableCell>
                </TableRow>
              ) : (
                miscari.map((m) => (
                  <TableRow key={m.id}>
                    <TableCell className="font-mono text-xs">NC {m.numar}</TableCell>
                    <TableCell className="whitespace-nowrap">{fmtDate(m.data)}</TableCell>
                    <TableCell>
                      <Link
                        href={`/contabilitate/fisa/${encodeURIComponent(m.corespondent_cod)}/?start=${start}&end=${end}`}
                        className="font-mono font-semibold text-primary hover:underline"
                      >
                        {m.corespondent_cod}
                      </Link>
                      <div className="text-xs text-muted-foreground truncate max-w-[200px]">
                        {m.corespondent_denumire}
                      </div>
                    </TableCell>
                    <TableCell className="text-sm">
                      <div>{m.explicatie}</div>
                      {m.nr_document && (
                        <StatusBadge tone="mute" dot={false} className="mt-1 text-[10px]">
                          {m.nr_document}
                        </StatusBadge>
                      )}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {Number(m.debit) !== 0 ? fmtMoney(m.debit) : "—"}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {Number(m.credit) !== 0 ? fmtMoney(m.credit) : "—"}
                    </TableCell>
                    <TableCell className="text-right font-mono font-semibold">
                      {fmtMoney(m.sold)}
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
