import { Head, Link, router } from "@inertiajs/react"
import { CheckCircle2, Download, AlertTriangle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"

interface BalantaRow {
  id: number
  cod: string
  denumire: string
  clasa: number
  tip: string
  si_d: string
  si_c: string
  prec_d: string
  prec_c: string
  cur_d: string
  cur_c: string
  tot_d: string
  tot_c: string
  sf_d: string
  sf_c: string
}

interface Props {
  an: number
  luna: number
  lunaAn: string
  dataSi: string | null
  toate: boolean
  echilibrat: boolean
  inchisa: boolean
  randuri: BalantaRow[]
  totaluri: Record<string, string>
}

function moneyCell(v: string) {
  return Number(v) !== 0 ? fmtMoney(v).replace(/\s*RON$/, "") : "—"
}

export default function Balanta({
  lunaAn,
  dataSi,
  toate,
  echilibrat,
  inchisa,
  randuri,
  totaluri,
}: Props) {
  function navigate(nextLuna: string, nextToate: boolean) {
    const params: Record<string, string> = { luna: nextLuna }
    if (nextToate) params.toate = "1"
    router.get("/contabilitate/balanta/", params)
  }

  return (
    <AppLayout>
      <Head title={`Balanță ${lunaAn} · Contabilitate`} />
      <PageHeader
        crumbs={[{ label: "Contabilitate" }, { label: "Balanță de verificare" }]}
        title={`Balanță de verificare — ${lunaAn}`}
        subtitle={
          dataSi
            ? `Solduri inițiale preluate la ${fmtDate(dataSi)} · Click pe simbolul contului pentru fișa de cont.`
            : "Fără solduri inițiale preluate încă (doar rulaje din notele contabile)."
        }
        actions={
          <>
            <StatusBadge tone={echilibrat ? "ok" : "bad"}>
              {echilibrat ? (
                <>
                  <CheckCircle2 className="size-3.5" />
                  Egalități D = C verificate
                </>
              ) : (
                <>
                  <AlertTriangle className="size-3.5" />
                  Dezechilibru în balanță
                </>
              )}
            </StatusBadge>
            <StatusBadge tone={inchisa ? "warn" : "mute"}>
              {inchisa ? "Lună închisă" : "Lună deschisă"}
            </StatusBadge>
            <Button variant="outline" asChild>
              <a
                href={`/contabilitate/balanta/export.csv?luna=${lunaAn}${toate ? "&toate=1" : ""}`}
              >
                <Download className="size-4" />
                Export CSV
              </a>
            </Button>
          </>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <Input
            type="month"
            className="w-44"
            value={lunaAn}
            onChange={(e) => navigate(e.target.value, toate)}
          />
          <div className="flex items-center gap-2">
            <Checkbox
              id="bal-toate"
              checked={toate}
              onCheckedChange={(c) => navigate(lunaAn, c === true)}
            />
            <Label htmlFor="bal-toate" className="text-sm font-normal cursor-pointer">
              Include și conturile fără rulaj/sold
            </Label>
          </div>
        </div>

        <div className="flex gap-2">
          <Button variant="outline" size="sm" asChild>
            <Link href={`/contabilitate/note/?luna=${lunaAn}`}>Note contabile</Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link href={`/contabilitate/inchidere/?luna=${lunaAn}`}>Închidere lună</Link>
          </Button>
        </div>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0 overflow-x-auto">
          <Table className="text-xs">
            <TableHeader>
              <TableRow className="bg-muted/40">
                <TableHead rowSpan={2} className="align-middle border-r">
                  Cont
                </TableHead>
                <TableHead rowSpan={2} className="align-middle border-r min-w-[200px]">
                  Denumire cont
                </TableHead>
                <TableHead colSpan={2} className="text-center border-r">
                  Solduri inițiale
                </TableHead>
                <TableHead colSpan={2} className="text-center border-r">
                  Rulaje precedente
                </TableHead>
                <TableHead colSpan={2} className="text-center border-r">
                  Rulaje curente
                </TableHead>
                <TableHead colSpan={2} className="text-center border-r">
                  Total sume
                </TableHead>
                <TableHead colSpan={2} className="text-center">
                  Solduri finale
                </TableHead>
              </TableRow>
              <TableRow className="bg-muted/20">
                <TableHead className="text-right">D</TableHead>
                <TableHead className="text-right border-r">C</TableHead>
                <TableHead className="text-right">D</TableHead>
                <TableHead className="text-right border-r">C</TableHead>
                <TableHead className="text-right">D</TableHead>
                <TableHead className="text-right border-r">C</TableHead>
                <TableHead className="text-right">D</TableHead>
                <TableHead className="text-right border-r">C</TableHead>
                <TableHead className="text-right">D</TableHead>
                <TableHead className="text-right">C</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {randuri.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={12} className="py-10 text-center text-sm text-muted-foreground">
                    Nu există mișcări sau solduri inițiale pentru această lună.
                  </TableCell>
                </TableRow>
              ) : (
                randuri.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="font-mono font-semibold border-r whitespace-nowrap">
                      <Link
                        href={`/contabilitate/fisa/${encodeURIComponent(r.cod)}/`}
                        className="text-primary hover:underline"
                      >
                        {r.cod}
                      </Link>
                    </TableCell>
                    <TableCell className="border-r truncate max-w-[260px]" title={r.denumire}>
                      {r.denumire}
                    </TableCell>
                    <TableCell className="text-right font-mono">{moneyCell(r.si_d)}</TableCell>
                    <TableCell className="text-right font-mono border-r">{moneyCell(r.si_c)}</TableCell>
                    <TableCell className="text-right font-mono">{moneyCell(r.prec_d)}</TableCell>
                    <TableCell className="text-right font-mono border-r">{moneyCell(r.prec_c)}</TableCell>
                    <TableCell className="text-right font-mono">{moneyCell(r.cur_d)}</TableCell>
                    <TableCell className="text-right font-mono border-r">{moneyCell(r.cur_c)}</TableCell>
                    <TableCell className="text-right font-mono font-medium">{moneyCell(r.tot_d)}</TableCell>
                    <TableCell className="text-right font-mono font-medium border-r">{moneyCell(r.tot_c)}</TableCell>
                    <TableCell className="text-right font-mono font-semibold text-primary">
                      {moneyCell(r.sf_d)}
                    </TableCell>
                    <TableCell className="text-right font-mono font-semibold text-primary">
                      {moneyCell(r.sf_c)}
                    </TableCell>
                  </TableRow>
                ))
              )}

              {randuri.length > 0 && (
                <TableRow className="bg-muted/50 font-bold border-t-2">
                  <TableCell colSpan={2} className="border-r">
                    TOTAL GENERAL
                  </TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.si_d)}</TableCell>
                  <TableCell className="text-right font-mono border-r">{moneyCell(totaluri.si_c)}</TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.prec_d)}</TableCell>
                  <TableCell className="text-right font-mono border-r">{moneyCell(totaluri.prec_c)}</TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.cur_d)}</TableCell>
                  <TableCell className="text-right font-mono border-r">{moneyCell(totaluri.cur_c)}</TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.tot_d)}</TableCell>
                  <TableCell className="text-right font-mono border-r">{moneyCell(totaluri.tot_c)}</TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.sf_d)}</TableCell>
                  <TableCell className="text-right font-mono">{moneyCell(totaluri.sf_c)}</TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
