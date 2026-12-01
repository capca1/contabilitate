import { Head, Link, router } from "@inertiajs/react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { ConfirmButton } from "@/components/ConfirmButton"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtDateTime } from "@/lib/format"

interface ImportRow {
  id: number
  nume_original: string
  creat_la: string
  cont_banca: string | null
  cont_iban: string | null
  data_start: string | null
  data_end: string | null
  nr_noi: number
  nr_duplicate: number
  nr_sarite: number
  stare: string
  stare_display: string
}

export default function Importuri({ importuri }: { importuri: ImportRow[] }) {
  return (
    <AppLayout>
      <Head title="Importuri extrase · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Extrase bancare", href: "/banca/" },
          { label: "Importuri" },
        ]}
        title="Istoric importuri"
        actions={
          <Button asChild>
            <Link href="/banca/">
              <Plus className="size-4" />
              Importă extras
            </Link>
          </Button>
        }
      />

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Fișier</TableHead>
                <TableHead>Cont</TableHead>
                <TableHead>Perioadă</TableHead>
                <TableHead className="text-right">Noi</TableHead>
                <TableHead className="text-right">Duplicate</TableHead>
                <TableHead className="text-right">Sărite</TableHead>
                <TableHead>Stare</TableHead>
                <TableHead className="px-5 text-right"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {importuri.length > 0 ? (
                importuri.map((i) => (
                  <TableRow key={i.id}>
                    <TableCell className="px-5">
                      <div className="font-semibold">{i.nume_original}</div>
                      <div className="text-xs text-muted-foreground">
                        {fmtDateTime(i.creat_la)}
                      </div>
                    </TableCell>
                    <TableCell>
                      {i.cont_banca ? (
                        <>
                          <div>{i.cont_banca}</div>
                          <div className="font-mono text-xs text-muted-foreground">
                            {i.cont_iban}
                          </div>
                        </>
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {i.data_start ? `${fmtDate(i.data_start)} – ${fmtDate(i.data_end)}` : ""}
                    </TableCell>
                    <TableCell className="text-right">{i.nr_noi}</TableCell>
                    <TableCell className="text-right">{i.nr_duplicate}</TableCell>
                    <TableCell className="text-right">{i.nr_sarite}</TableCell>
                    <TableCell>
                      <StatusBadge
                        tone={
                          i.stare === "importat" ? "ok" : i.stare === "eroare" ? "bad" : "warn"
                        }
                      >
                        {i.stare_display}
                      </StatusBadge>
                    </TableCell>
                    <TableCell className="px-5 text-right">
                      <div className="flex justify-end gap-1.5">
                        {i.stare !== "importat" && (
                          <Button variant="outline" size="sm" asChild>
                            <Link href={`/banca/import/${i.id}/`}>Continuă</Link>
                          </Button>
                        )}
                        <ConfirmButton
                          label="Șterge"
                          title="Ștergi importul și toate tranzacțiile lui?"
                          description="Potrivirile confirmate aferente acestor tranzacții se vor desface."
                          confirmLabel="Șterge"
                          destructive
                          variant="outline"
                          size="sm"
                          onConfirm={() => router.post(`/banca/import/${i.id}/anuleaza/`)}
                        />
                      </div>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={8} className="px-5 py-8 text-center text-muted-foreground">
                    Niciun import.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
