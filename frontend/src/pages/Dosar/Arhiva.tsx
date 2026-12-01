import { Head } from "@inertiajs/react"
import { Download } from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDateTime, fmtFileSize } from "@/lib/format"

interface Pachet {
  id: number
  creat_la: string
  nume: string
  nr_fisiere: number
  dimensiune: number
  sursa: string
  nr_lipsuri: number
}

export default function Arhiva({
  grupuri,
}: {
  grupuri: { luna_label: string; pachete: Pachet[] }[]
}) {
  return (
    <AppLayout>
      <Head title="Arhiva dosarelor · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Dosar contabil", href: "/dosar/" },
          { label: "Arhivă" },
        ]}
        title="Arhiva dosarelor lunare"
        subtitle="Copii ale pachetelor generate sau trimise la contabilitate, păstrate pe server, grupate pe lună."
      />

      {grupuri.length > 0 ? (
        <div className="space-y-4">
          {grupuri.map((g) => (
            <Card key={g.luna_label}>
              <CardHeader className="border-b py-3.5">
                <CardTitle className="text-base capitalize">{g.luna_label}</CardTitle>
              </CardHeader>
              <CardContent className="pt-4 space-y-2.5">
                {g.pachete.map((p) => (
                  <div
                    key={p.id}
                    className="flex flex-wrap items-center justify-between gap-2 text-sm"
                  >
                    <a
                      href={`/dosar/arhiva/${p.id}/`}
                      className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
                    >
                      <Download className="size-3.5" />
                      {fmtDateTime(p.creat_la)} · {p.nume}
                    </a>
                    <span className="text-xs text-muted-foreground">
                      {p.nr_fisiere} fișiere · {fmtFileSize(p.dimensiune)} · {p.sursa}
                      {p.nr_lipsuri > 0 ? ` · ${p.nr_lipsuri} lipsuri` : ""}
                    </span>
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            Nu există pachete arhivate încă.
          </CardContent>
        </Card>
      )}
    </AppLayout>
  )
}
