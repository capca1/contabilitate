import { Head, Link } from "@inertiajs/react"
import { Plus, Users } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney } from "@/lib/format"

interface ContRow {
  cod: string
  eticheta: string
  cont_cod: string
  sold: string
  nr: number
  directie_label: string
}

interface SectiuneRol {
  cod: string
  eticheta: string
  datorie_firma: string
  de_recuperat: string
  conturi: ContRow[]
}

interface PersoanaRow {
  id: number
  nume: string
  cnp: string
  activ: boolean
  roluri: string
  roluri_coduri: string[]
  roluri_etichete: string[]
  datorie_firma: string
  de_recuperat: string
  sold_total: string
  sectiuni: SectiuneRol[]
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
        crumbs={[{ label: "Trezorerie" }, { label: "Decontări persoane" }]}
        title="Decontări cu persoane"
        subtitle="Evidență separată pe roluri și conturi contabile (421 salarii, 421.MANDAT, 542 avansuri, 4551 împrumuturi asociat, 457 dividende), fără compensarea între roluri."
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
            așteaptă alocarea (deschide persoana pentru confirmare pe rol și cont).
          </AlertDescription>
        </Alert>
      )}

      {persoane.length > 0 ? (
        <div className="space-y-5">
          {persoane.map((p) => {
            const datorie = Number(p.datorie_firma)
            const recuperat = Number(p.de_recuperat)
            return (
              <Card key={p.id}>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 border-b py-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="text-lg">
                        <Link
                          href={`/persoane/${p.id}/`}
                          className="text-primary hover:underline"
                        >
                          {p.nume}
                        </Link>
                      </CardTitle>
                      {p.cnp && <span className="text-xs text-muted-foreground">CNP {p.cnp}</span>}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {p.roluri_etichete.length > 0 ? (
                        p.roluri_etichete.map((et, i) => (
                          <StatusBadge key={i} tone="info" dot={false}>
                            {et}
                          </StatusBadge>
                        ))
                      ) : (
                        <StatusBadge tone="mute" dot={false}>
                          {p.roluri || "Fără roluri configurate"}
                        </StatusBadge>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {datorie > 0 && (
                      <StatusBadge tone="warn">
                        De plată: {fmtMoney(p.datorie_firma)}
                      </StatusBadge>
                    )}
                    {recuperat > 0 && (
                      <StatusBadge tone="bad">
                        De justificat/încasat: {fmtMoney(p.de_recuperat)}
                      </StatusBadge>
                    )}
                    {datorie === 0 && recuperat === 0 && (
                      <StatusBadge tone="ok">Solduri echilibrate</StatusBadge>
                    )}
                    <Button variant="outline" size="sm" asChild>
                      <Link href={`/persoane/${p.id}/`}>Deschide</Link>
                    </Button>
                  </div>
                </CardHeader>

                {p.sectiuni.length > 0 && (
                  <CardContent className="pt-4 space-y-4">
                    {p.sectiuni.map((sec) => (
                      <div key={sec.cod} className="space-y-2">
                        <div className="flex items-center justify-between text-xs font-medium text-muted-foreground uppercase tracking-wide">
                          <span>{sec.eticheta}</span>
                          <span>
                            {Number(sec.datorie_firma) > 0 && `Datorie firmă: ${fmtMoney(sec.datorie_firma)}`}
                            {Number(sec.datorie_firma) > 0 && Number(sec.de_recuperat) > 0 && " · "}
                            {Number(sec.de_recuperat) > 0 && `De justificat: ${fmtMoney(sec.de_recuperat)}`}
                          </span>
                        </div>
                        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                          {sec.conturi.map((c) => {
                            const val = Number(c.sold)
                            return (
                              <KpiCard
                                key={c.cod}
                                label={`${c.cont_cod} · ${c.eticheta}`}
                                value={fmtMoney(c.sold)}
                                tone={val < 0 ? "bad" : val > 0 ? "warn" : "default"}
                                href={`/persoane/${p.id}/?categorie=${c.cod}`}
                                description={c.directie_label}
                              />
                            )
                          })}
                        </div>
                      </div>
                    ))}
                  </CardContent>
                )}
              </Card>
            )
          })}
        </div>
      ) : (
        <Card>
          <CardContent className="py-10 text-center space-y-2 text-sm text-muted-foreground">
            <Users className="size-8 mx-auto opacity-50" />
            <div>
              Nicio persoană încă. Adaugă persoana, bifează rolurile (salariat, administrator,
              asociat) și variantele de nume / IBAN pentru recunoașterea automată din extrase.
            </div>
          </CardContent>
        </Card>
      )}
    </AppLayout>
  )
}
