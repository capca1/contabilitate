import { Head, Link, usePage } from "@inertiajs/react"
import { AlertTriangle, ArrowRight, Clock, Inbox, Info, Plus, RefreshCw, TrendingUp } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { AnafChip, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate, fmtMoney } from "@/lib/format"
import type { SharedPageProps } from "@/types/inertia"

interface Props {
  aziStr: string
  lunaNume: string
  de_trimis: {
    id: number
    numar_complet: string
    client: string
    total: string
    moneda: string
    stare_anaf: string
  }[]
  contracte_expira: {
    id: number
    numar: string
    partener: string
    data_sfarsit: string | null
    zile: number | null
  }[]
  contracte_facturare: {
    id: number
    numar: string
    partener: string
    urmatoarea_facturare: string | null
    valoare: string | null
    moneda: string
  }[]
  prelucrare: number
  primite_nr: number
  primite_suma: string
  emise_luna_nr: number
  emise_luna_suma: string
  activitate: {
    doc: string
    url: string
    partener: string
    suma: string | null
    sub: string
    emisa: boolean | null
    stare_anaf: string | null
  }[]
  leg: {
    accessValid: boolean
    serial: string
    stareAccesDisplay: string
    refreshExpira: string | null
    zilePanaLaReautorizare: number | null
    avertizare: string | null
  } | null
}

export default function Dashboard(props: Props) {
  const { auth, firma } = usePage<SharedPageProps>().props
  const {
    aziStr,
    lunaNume,
    de_trimis,
    contracte_expira = [],
    contracte_facturare = [],
    prelucrare,
    primite_nr,
    primite_suma,
    emise_luna_nr,
    emise_luna_suma,
    activitate,
    leg,
  } = props

  return (
    <AppLayout>
      <Head title="Panou · Contabilitate" />
      <PageHeader
        crumbs={[{ label: aziStr }]}
        title={`Bună ziua, ${auth.user?.firstName ?? ""}`}
        subtitle={`${firma?.denumire ?? ""} — iată ce necesită atenția ta astăzi.`}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href="/anaf/documente/">Documente ANAF</Link>
            </Button>
            <Button asChild>
              <Link href="/facturi/noua/">
                <Plus className="size-4" />
                Factură nouă
              </Link>
            </Button>
          </>
        }
      />

      <div className="space-y-3">
        {de_trimis.slice(0, 3).map((f) => (
          <Alert
            key={f.id}
            className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
          >
            <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
            <div className="flex flex-1 flex-wrap items-center justify-between gap-3">
              <AlertDescription className="text-current">
                <strong>
                  {f.stare_anaf === "netrimisa"
                    ? "Factura așteaptă trimiterea la ANAF: "
                    : f.stare_anaf === "nok"
                      ? "Factura a fost respinsă de ANAF: "
                      : "Eroare la transmiterea facturii: "}
                </strong>
                {f.numar_complet} · {f.client} · {fmtMoney(f.total, f.moneda)}.
                {f.stare_anaf === "netrimisa" &&
                  " Termen legal: 5 zile lucrătoare de la emitere."}
              </AlertDescription>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/facturi/${f.id}/`}>Deschide</Link>
              </Button>
            </div>
          </Alert>
        ))}

        {contracte_facturare.slice(0, 3).map((c) => (
          <Alert
            key={`cf-${c.id}`}
            className="border-indigo-200 bg-indigo-50/70 text-indigo-950 dark:border-indigo-800/60 dark:bg-indigo-950/40 dark:text-indigo-200"
          >
            <Clock className="size-4 text-indigo-600 dark:text-indigo-400" />
            <div className="flex flex-1 flex-wrap items-center justify-between gap-3">
              <AlertDescription className="text-current">
                <strong>Contract de facturat:</strong> #{c.numar} · {c.partener}
                {c.urmatoarea_facturare ? ` · scadent ${fmtDate(c.urmatoarea_facturare)}` : ""}
                {c.valoare ? ` · ${fmtMoney(c.valoare, c.moneda)}` : ""}.
              </AlertDescription>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/contracte/${c.id}/`}>Emite factură</Link>
              </Button>
            </div>
          </Alert>
        ))}

        {contracte_expira.slice(0, 3).map((c) => (
          <Alert
            key={`ce-${c.id}`}
            className="border-amber-200 bg-amber-50/70 text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
          >
            <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
            <div className="flex flex-1 flex-wrap items-center justify-between gap-3">
              <AlertDescription className="text-current">
                <strong>
                  {c.zile !== null && c.zile < 0
                    ? "Contract expirat: "
                    : c.zile === 0
                      ? "Contract expiră astăzi: "
                      : `Contract expiră în ${c.zile} zile: `}
                </strong>
                #{c.numar} · {c.partener}
                {c.data_sfarsit ? ` (până la ${fmtDate(c.data_sfarsit)})` : ""}.
              </AlertDescription>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/contracte/${c.id}/`}>Vezi contract</Link>
              </Button>
            </div>
          </Alert>
        ))}

        {firma?.mediu_anaf === "test" && (
          <Alert className="border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/60 dark:bg-blue-950/40 dark:text-blue-200">
            <Info className="size-4 text-blue-600 dark:text-blue-400" />
            <AlertDescription className="text-current">
              <strong>Mediu de emitere: Test.</strong> Facturile trimise acum nu au efect fiscal și
              nu ajung la clienți. Schimbarea pe Producție se face din Administrare → Firme.
            </AlertDescription>
          </Alert>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="De trimis la ANAF"
          value={de_trimis.length}
          icon={Clock}
          tone={de_trimis.length > 0 ? "warn" : "default"}
          description={
            de_trimis.length > 0
              ? `cea mai veche: ${de_trimis[0].numar_complet}`
              : "Nimic în așteptare"
          }
          href="/facturi/?stare=netrimisa"
        />
        <KpiCard
          label="În prelucrare"
          value={prelucrare}
          icon={RefreshCw}
          description={prelucrare > 0 ? "ANAF le procesează" : "Nimic în așteptare"}
          href="/facturi/?stare=in_prelucrare"
        />
        <KpiCard
          label="Facturi primite (60 zile)"
          value={primite_nr}
          icon={Inbox}
          description={`${fmtMoney(primite_suma, "RON")} în total`}
          href="/anaf/documente/"
        />
        <KpiCard
          label={`Emise în ${lunaNume}`}
          value={fmtMoney(emise_luna_suma)}
          unit="RON"
          icon={TrendingUp}
          description={`${emise_luna_nr} ${emise_luna_nr === 1 ? "factură" : "facturi"}`}
          href="/facturi/"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_320px] items-start">
        <Card className="overflow-hidden">
          <CardHeader className="flex-row items-center justify-between border-b py-4">
            <CardTitle className="text-base">Activitate recentă</CardTitle>
            <Link
              href="/facturi/"
              className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
            >
              Toate facturile <ArrowRight className="size-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="px-5">Document</TableHead>
                  <TableHead>Partener</TableHead>
                  <TableHead className="text-right">Valoare</TableHead>
                  <TableHead className="px-5">Stare</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {activitate.length > 0 ? (
                  activitate.map((a, idx) => (
                    <TableRow key={`${a.url}-${idx}`}>
                      <TableCell className="px-5">
                        <Link href={a.url} className="font-semibold text-primary hover:underline">
                          {a.doc}
                        </Link>
                        <div className="text-xs text-muted-foreground">{a.sub}</div>
                      </TableCell>
                      <TableCell>{a.partener}</TableCell>
                      <TableCell className="text-right font-medium">
                        {a.suma !== null ? fmtMoney(a.suma) : ""}
                      </TableCell>
                      <TableCell className="px-5">
                        {a.emisa !== null && a.stare_anaf !== null ? (
                          <AnafChip emisa={a.emisa} stare_anaf={a.stare_anaf} />
                        ) : (
                          <StatusBadge tone="info">Primită</StatusBadge>
                        )}
                      </TableCell>
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell colSpan={4} className="px-5 py-8 text-center text-muted-foreground">
                      Încă nu există activitate. Emite prima factură sau sincronizează documentele
                      ANAF.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader className="flex-row items-center justify-between pb-3">
              <CardTitle className="text-base">Conexiune ANAF</CardTitle>
              {leg ? (
                leg.accessValid ? (
                  <StatusBadge tone="ok">Activă</StatusBadge>
                ) : (
                  <StatusBadge tone="warn">Necesită atenție</StatusBadge>
                )
              ) : (
                <StatusBadge tone="bad">Neconectată</StatusBadge>
              )}
            </CardHeader>
            <CardContent className="space-y-3">
              {leg ? (
                <>
                  <p className="text-sm text-muted-foreground">
                    Certificat {leg.serial} · {leg.stareAccesDisplay}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Reautorizare cu certificatul: {fmtDate(leg.refreshExpira)}
                    {leg.zilePanaLaReautorizare !== null &&
                      ` (peste ${leg.zilePanaLaReautorizare} zile)`}
                  </p>
                  {leg.avertizare && (
                    <Alert className="border-amber-200 bg-amber-50/70 dark:border-amber-800/60 dark:bg-amber-950/40">
                      <AlertTitle className="text-xs">{leg.avertizare}</AlertTitle>
                    </Alert>
                  )}
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Firma nu este conectată la ANAF. Fără conexiune nu se pot trimite facturi.
                </p>
              )}
              <Button variant="outline" size="sm" className="w-full" asChild>
                <Link href="/anaf/">Gestionează conexiunea</Link>
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Scurtături</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              <Button variant="outline" className="justify-start" asChild>
                <Link href="/facturi/noua/">Emite o factură</Link>
              </Button>
              <Button variant="outline" className="justify-start" asChild>
                <Link href="/dosar/">Dosarul lunii pentru contabil</Link>
              </Button>
              <Button variant="outline" className="justify-start" asChild>
                <Link href="/clienti/nou/">Adaugă un client</Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </AppLayout>
  )
}
