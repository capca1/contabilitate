import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { BookOpen, Lock, Plus, Search, Sparkles, Trash2 } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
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
import { ConfirmButton } from "@/components/ConfirmButton"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface NotaRow {
  id: number
  numar: number
  data: string
  tip: string
  tip_display: string
  nr_document: string
  explicatie: string
  total: string
  linii: {
    id: number
    debit_cod: string
    debit_den: string
    credit_cod: string
    credit_den: string
    suma: string
    explicatie: string
  }[]
}

interface Props {
  an: number
  luna: number
  lunaAn: string
  inchisa: boolean
  tip: string
  q: string
  tipuri: [string, string][]
  rulajTotal: string
  note: NotaRow[]
}

export default function NoteContabile({
  lunaAn,
  inchisa,
  tip,
  q,
  tipuri,
  rulajTotal,
  note,
}: Props) {
  const [search, setSearch] = useState(q)

  function applyFilter(nextLuna: string, nextTip: string, nextQ: string) {
    const params: Record<string, string> = { luna: nextLuna }
    if (nextTip && nextTip !== "all") params.tip = nextTip
    if (nextQ.trim()) params.q = nextQ.trim()
    router.get("/contabilitate/note/", params, { preserveState: true, replace: true })
  }

  return (
    <AppLayout>
      <Head title="Note contabile · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Contabilitate" }, { label: "Note contabile (Registrul Jurnal)" }]}
        title="Note contabile"
        subtitle="Registrul jurnal al înregistrărilor manuale și automate din facturi, bancă, salarii și închidere de lună."
        actions={
          <>
            <ConfirmButton
              variant="outline"
              disabled={inchisa}
              label={
                <>
                  <Sparkles className="size-4" />
                  Preia automat din lună
                </>
              }
              title={`Preiei notele contabile automate pentru ${lunaAn}?`}
              description="Se generează note contabile pentru facturile emise, facturile e-Factura primite, tranzacțiile bancare potrivite și obligațiile persoanelor care nu au deja notă contabilă (fără dublare)."
              confirmLabel="Generează notele"
              onConfirm={() =>
                router.post("/contabilitate/note/preia-luna/", { luna_an: lunaAn })
              }
            />
            <Button asChild disabled={inchisa}>
              <Link href="/contabilitate/note/noua/">
                <Plus className="size-4" />
                Notă manuală
              </Link>
            </Button>
          </>
        }
      />

      {inchisa && (
        <Alert className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
          <Lock className="size-4 text-amber-600" />
          <AlertDescription className="text-current text-xs">
            Luna <strong>{lunaAn}</strong> este închisă. Pentru a adăuga sau șterge note, redeschide
            perioada din modulul{" "}
            <Link href={`/contabilitate/inchidere/?luna=${lunaAn}`} className="underline font-semibold">
              Închidere de lună
            </Link>
            .
          </AlertDescription>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Note în lună" value={note.length} icon={BookOpen} />
        <KpiCard label="Rulaj total lună (D = C)" value={fmtMoney(rulajTotal)} />
        <KpiCard
          label="Stare perioadă"
          value={inchisa ? "Închisă" : "Deschisă"}
          tone={inchisa ? "warn" : "ok"}
          href={`/contabilitate/inchidere/?luna=${lunaAn}`}
          description="Mergi la închidere de lună →"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Input
            type="month"
            className="w-44"
            value={lunaAn}
            onChange={(e) => applyFilter(e.target.value, tip || "all", search)}
          />
          <Select value={tip || "all"} onValueChange={(v) => applyFilter(lunaAn, v, search)}>
            <SelectTrigger className="w-60">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Toate tipurile de note</SelectItem>
              {tipuri.map(([k, v]) => (
                <SelectItem key={k} value={k}>
                  {v}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            applyFilter(lunaAn, tip || "all", search)
          }}
          className="flex items-center gap-2 w-full sm:w-auto"
        >
          <div className="relative flex-1 sm:w-64">
            <Search className="size-4 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Caută cont, document, explicație…"
              className="pl-8"
            />
          </div>
          <Button type="submit" variant="outline">
            Caută
          </Button>
        </form>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-28">NC / Dată</TableHead>
                <TableHead>Tip & Explicație</TableHead>
                <TableHead>Articole contabile (Debit = Credit)</TableHead>
                <TableHead className="text-right w-32">Total notă</TableHead>
                <TableHead className="w-14 text-right"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {note.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="py-10 text-center text-sm text-muted-foreground">
                    Nicio notă contabilă în această lună. Folosește „Preia automat din lună” sau
                    adaugă o notă manuală.
                  </TableCell>
                </TableRow>
              ) : (
                note.map((n) => (
                  <TableRow key={n.id}>
                    <TableCell className="align-top whitespace-nowrap">
                      <div className="font-semibold">NC {n.numar}</div>
                      <div className="text-xs text-muted-foreground">{fmtDate(n.data)}</div>
                    </TableCell>
                    <TableCell className="align-top max-w-[300px]">
                      <StatusBadge tone="mute" dot={false}>
                        {n.tip_display}
                      </StatusBadge>
                      <div className="text-sm font-medium mt-1">{n.explicatie}</div>
                      {n.nr_document && (
                        <div className="text-xs text-muted-foreground">Doc: {n.nr_document}</div>
                      )}
                    </TableCell>
                    <TableCell className="align-top">
                      <div className="space-y-1">
                        {n.linii.map((l) => (
                          <div
                            key={l.id}
                            className="flex items-center justify-between gap-4 text-xs font-mono"
                          >
                            <span>
                              <Link
                                href={`/contabilitate/fisa/${encodeURIComponent(l.debit_cod)}/`}
                                className="text-primary hover:underline font-semibold"
                                title={l.debit_den}
                              >
                                {l.debit_cod}
                              </Link>
                              {" = "}
                              <Link
                                href={`/contabilitate/fisa/${encodeURIComponent(l.credit_cod)}/`}
                                className="text-primary hover:underline font-semibold"
                                title={l.credit_den}
                              >
                                {l.credit_cod}
                              </Link>
                            </span>
                            <span>{fmtMoney(l.suma)}</span>
                          </div>
                        ))}
                      </div>
                    </TableCell>
                    <TableCell className="align-top text-right font-semibold whitespace-nowrap">
                      {fmtMoney(n.total)}
                    </TableCell>
                    <TableCell className="align-top text-right">
                      {!inchisa && (
                        <ConfirmButton
                          size="sm"
                          variant="ghost"
                          destructive
                          label={<Trash2 className="size-3.5 text-destructive" />}
                          title={`Ștergi nota NC ${n.numar}?`}
                          description="Nota contabilă va fi ștearsă definitiv și va dispărea din balanța lunii."
                          confirmLabel="Șterge"
                          onConfirm={() => router.post(`/contabilitate/note/${n.id}/sterge/`)}
                        />
                      )}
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
