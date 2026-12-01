import { Head, Link } from "@inertiajs/react"
import { Plus } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney } from "@/lib/format"

interface PersoanaRow {
  id: number
  nume: string
  roluri: string
  sold_total: string
  categorii: {
    cod: string
    eticheta: string
    sold: string
    nr: number
  }[]
}

export default function Lista({
  persoane,
  nr_propuneri,
}: {
  persoane: PersoanaRow[]
  nr_propuneri: number
}) {
  return (
    <AppLayout>
      <Head title="Decontări persoane · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Bani" }, { label: "Decontări persoane" }]}
        title="Decontări cu persoane"
        subtitle="Soldurile administratorului, asociaților și salariaților, ținute separat pe categorii: salariu, avansuri spre decontare, împrumuturi, cheltuieli plătite din fonduri proprii, dividende."
        actions={
          <Button asChild>
            <Link href="/persoane/noua/">
              <Plus className="size-4" />
              Persoană
            </Link>
          </Button>
        }
      />

      {nr_propuneri > 0 && (
        <Alert className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200">
          <AlertDescription className="text-current">
            <strong>{nr_propuneri} tranzacții din extrase</strong> par să privească o persoană și
            așteaptă alocarea (deschide persoana).
          </AlertDescription>
        </Alert>
      )}

      {persoane.length > 0 ? (
        <div className="space-y-4">
          {persoane.map((p) => {
            const totalNum = Number(p.sold_total)
            return (
              <Card key={p.id}>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 border-b py-4">
                  <div>
                    <CardTitle className="text-lg">
                      <Link
                        href={`/persoane/${p.id}/`}
                        className="text-primary hover:underline"
                      >
                        {p.nume}
                      </Link>
                    </CardTitle>
                    {p.roluri && (
                      <p className="text-xs text-muted-foreground mt-0.5">{p.roluri}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      tone={totalNum > 0 ? "warn" : totalNum < 0 ? "bad" : "ok"}
                    >
                      Sold net {fmtMoney(p.sold_total)}
                    </StatusBadge>
                    <Button variant="outline" size="sm" asChild>
                      <Link href={`/persoane/${p.id}/`}>Deschide</Link>
                    </Button>
                  </div>
                </CardHeader>
                {p.categorii.length > 0 && (
                  <CardContent className="pt-4">
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {p.categorii.map((c) => {
                        const val = Number(c.sold)
                        return (
                          <KpiCard
                            key={c.cod}
                            label={c.eticheta}
                            value={fmtMoney(c.sold)}
                            tone={val < 0 ? "bad" : "default"}
                            description={
                              val > 0
                                ? "firma datorează"
                                : val < 0
                                  ? "persoana datorează / de justificat"
                                  : "echilibrat"
                            }
                          />
                        )
                      })}
                    </div>
                  </CardContent>
                )}
              </Card>
            )
          })}
        </div>
      ) : (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            Nicio persoană încă. Adaugă persoana cu variantele de nume din extrase ca să fie
            recunoscută în tranzacții.
          </CardContent>
        </Card>
      )}
    </AppLayout>
  )
}
