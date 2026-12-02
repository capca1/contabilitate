import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Calculator, CheckCircle2, Lock, LockOpen } from "lucide-react"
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
import { ConfirmButton } from "@/components/ConfirmButton"
import { FormField } from "@/components/FormField"
import { KpiCard } from "@/components/KpiCard"
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtMoney } from "@/lib/format"

interface Props {
  an: number
  luna: number
  lunaAn: string
  inchisa: boolean
  notaTvaId: number | null
  notaRezultatId: number | null
  platitorTva: boolean
  tva: {
    colectata: string
    deductibila: string
    diferenta: string
    tip: "de_plata" | "de_recuperat" | "zero"
  }
  inchidere121: {
    necesara: boolean
    total_venituri: string
    total_cheltuieli: string
    venituri: { cod: string; denumire: string; suma: string; debit: string; credit: string }[]
    cheltuieli: { cod: string; denumire: string; suma: string; debit: string; credit: string }[]
  }
  fiscal: {
    venituri_luna: string
    cheltuieli_luna: string
    rezultat_brut: string
    micro_1: string
    micro_3: string
    profit_16: string
  }
}

export default function InchidereLuna({
  lunaAn,
  inchisa,
  notaTvaId,
  notaRezultatId,
  platitorTva,
  tva,
  inchidere121,
  fiscal,
}: Props) {
  const [regimImp, setRegimImp] = useState("micro")
  const [sumaImp, setSumaImp] = useState(fiscal.micro_1)

  function handleRegimChange(nextRegim: string) {
    setRegimImp(nextRegim)
    if (nextRegim === "micro") setSumaImp(fiscal.micro_1)
    else if (nextRegim === "micro3") setSumaImp(fiscal.micro_3)
    else setSumaImp(fiscal.profit_16)
  }

  return (
    <AppLayout>
      <Head title={`Închidere lună ${lunaAn} · Contabilitate`} />
      <PageHeader
        crumbs={[{ label: "Contabilitate" }, { label: "Închidere de lună & Fiscal" }]}
        title={`Închidere de lună (${lunaAn})`}
        subtitle="Regularizare TVA, calcul impozit micro/profit, închidere venituri și cheltuieli în 121 și blocare perioadă."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="month"
              className="w-44"
              value={lunaAn}
              onChange={(e) =>
                router.get("/contabilitate/inchidere/", { luna: e.target.value })
              }
            />
            <StatusBadge tone={inchisa ? "warn" : "ok"} className="h-9 px-3">
              {inchisa ? "Perioadă închisă" : "Perioadă deschisă"}
            </StatusBadge>
            <Button variant="outline" asChild>
              <Link href={`/contabilitate/balanta/?luna=${lunaAn}`}>Vezi balanța</Link>
            </Button>
          </div>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Venituri lună (Clasa 7)" value={fmtMoney(fiscal.venituri_luna)} />
        <KpiCard label="Cheltuieli lună (Clasa 6)" value={fmtMoney(fiscal.cheltuieli_luna)} />
        <KpiCard
          label="Rezultat contabil brut"
          value={fmtMoney(fiscal.rezultat_brut)}
          tone={Number(fiscal.rezultat_brut) >= 0 ? "ok" : "bad"}
        />
        <KpiCard
          label="TVA de plată / recuperat"
          value={platitorTva ? fmtMoney(tva.diferenta) : "Neplătitor TVA"}
          tone={tva.tip === "de_plata" ? "warn" : "default"}
          description={
            platitorTva
              ? tva.tip === "de_plata"
                ? "TVA de plată (4423)"
                : tva.tip === "de_recuperat"
                  ? "TVA de recuperat (4424)"
                  : "Sold TVA zero"
              : undefined
          }
        />
      </div>

      {/* Pas 1: Regularizare TVA */}
      {platitorTva && (
        <Card>
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
            <CardTitle className="text-base">
              1. Regularizare TVA (4426 / 4427 → 4423 / 4424)
            </CardTitle>
            {notaTvaId ? (
              <StatusBadge tone="ok">Regularizare generată</StatusBadge>
            ) : (
              <ConfirmButton
                disabled={inchisa || (Number(tva.colectata) === 0 && Number(tva.deductibila) === 0)}
                label="Generează nota TVA"
                title={`Generezi regularizarea TVA pentru ${lunaAn}?`}
                description={`Se vor închide 4427 (${fmtMoney(tva.colectata)}) și 4426 (${fmtMoney(tva.deductibila)}) în 4423 / 4424.`}
                confirmLabel="Generează"
                onConfirm={() =>
                  router.post("/contabilitate/inchidere/tva/", { luna_an: lunaAn })
                }
              />
            )}
          </CardHeader>
          <CardContent className="pt-4 grid gap-4 sm:grid-cols-3 text-sm">
            <div>
              <div className="text-xs text-muted-foreground">4427 · TVA colectată</div>
              <div className="font-semibold text-base">{fmtMoney(tva.colectata)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">4426 · TVA deductibilă</div>
              <div className="font-semibold text-base">{fmtMoney(tva.deductibila)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Rezultat TVA</div>
              <div className="font-semibold text-base">{fmtMoney(tva.diferenta)}</div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Pas 2: Calcul fiscal & înregistrare impozit */}
      <Card>
        <CardHeader className="border-b py-4">
          <CardTitle className="text-base flex items-center gap-2">
            <Calculator className="size-4" />
            2. Calcul fiscal orientativ & înregistrare impozit
          </CardTitle>
        </CardHeader>
        <CardContent className="pt-4 grid gap-6 lg:grid-cols-[1fr_360px]">
          <div className="grid gap-3 sm:grid-cols-3 text-sm">
            <div className="rounded-md border p-3">
              <div className="text-xs text-muted-foreground">Micro 1% din venituri</div>
              <div className="text-lg font-bold mt-1">{fmtMoney(fiscal.micro_1)}</div>
              <div className="text-xs text-muted-foreground mt-1">Notă: 698 = 4418</div>
            </div>
            <div className="rounded-md border p-3">
              <div className="text-xs text-muted-foreground">Micro 3% din venituri</div>
              <div className="text-lg font-bold mt-1">{fmtMoney(fiscal.micro_3)}</div>
              <div className="text-xs text-muted-foreground mt-1">Notă: 698 = 4418</div>
            </div>
            <div className="rounded-md border p-3">
              <div className="text-xs text-muted-foreground">Impozit pe profit (16%)</div>
              <div className="text-lg font-bold mt-1">{fmtMoney(fiscal.profit_16)}</div>
              <div className="text-xs text-muted-foreground mt-1">Notă: 691 = 4411</div>
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              router.post("/contabilitate/inchidere/impozit/", {
                luna_an: lunaAn,
                regim: regimImp === "profit" ? "profit" : "micro",
                suma: sumaImp,
              })
            }}
            className="space-y-3 rounded-md border p-4 bg-muted/20"
          >
            <div className="text-xs font-semibold">Înregistrează nota de impozit în {lunaAn}</div>
            <div className="grid gap-2 grid-cols-2">
              <FormField id="imp-reg" label="Regim">
                <Select value={regimImp} onValueChange={handleRegimChange}>
                  <SelectTrigger id="imp-reg">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="micro">Micro 1% (698=4418)</SelectItem>
                    <SelectItem value="micro3">Micro 3% (698=4418)</SelectItem>
                    <SelectItem value="profit">Profit 16% (691=4411)</SelectItem>
                  </SelectContent>
                </Select>
              </FormField>
              <FormField id="imp-sum" label="Sumă (RON)">
                <Input
                  id="imp-sum"
                  inputMode="decimal"
                  value={sumaImp}
                  onChange={(e) => setSumaImp(e.target.value)}
                />
              </FormField>
            </div>
            <Button type="submit" size="sm" variant="outline" className="w-full" disabled={inchisa}>
              Generează nota de impozit
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Pas 3: Închidere 6/7 în 121 */}
      <Card className="overflow-hidden">
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
          <div>
            <CardTitle className="text-base">
              3. Închidere conturi de venituri și cheltuieli (121)
            </CardTitle>
            <p className="text-xs text-muted-foreground mt-0.5">
              Transferă soldurile claselor 7 și 6 în contul 121 (Profit sau pierdere).
            </p>
          </div>
          {!inchidere121.necesara ? (
            <StatusBadge tone="ok">
              {notaRezultatId ? "Conturile 6/7 sunt închise în 121" : "Fără solduri de închis"}
            </StatusBadge>
          ) : (
            <ConfirmButton
              disabled={inchisa}
              label="Execută închiderea în 121"
              title={`Închizi veniturile și cheltuielile în 121 pentru ${lunaAn}?`}
              description={`Venituri: ${fmtMoney(inchidere121.total_venituri)} · Cheltuieli: ${fmtMoney(inchidere121.total_cheltuieli)}.`}
              confirmLabel="Generează nota 121"
              onConfirm={() =>
                router.post("/contabilitate/inchidere/rezultat/", { luna_an: lunaAn })
              }
            />
          )}
        </CardHeader>
        {inchidere121.necesara && (
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Articol</TableHead>
                  <TableHead>Cont</TableHead>
                  <TableHead className="text-right">Sumă</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {[...inchidere121.venituri, ...inchidere121.cheltuieli].map((x, idx) => (
                  <TableRow key={idx}>
                    <TableCell className="font-mono text-xs">
                      {x.debit} = {x.credit}
                    </TableCell>
                    <TableCell className="text-sm">
                      {x.cod} — {x.denumire}
                    </TableCell>
                    <TableCell className="text-right font-mono">{fmtMoney(x.suma)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        )}
      </Card>

      {/* Pas 4: Blocare / Redeschidere lună */}
      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 py-4">
          <div className="space-y-1">
            <CardTitle className="text-base flex items-center gap-2">
              {inchisa ? (
                <Lock className="size-4 text-amber-600" />
              ) : (
                <CheckCircle2 className="size-4 text-emerald-600" />
              )}
              4. Blocare perioadă contabilă ({lunaAn})
            </CardTitle>
            <p className="text-xs text-muted-foreground">
              O lună închisă nu mai permite adăugarea, generarea sau ștergerea notelor contabile.
            </p>
          </div>
          {inchisa ? (
            <ConfirmButton
              variant="outline"
              label={
                <>
                  <LockOpen className="size-4" />
                  Redeschide luna
                </>
              }
              title={`Redeschizi luna ${lunaAn}?`}
              description="Vei putea adăuga sau modifica din nou note contabile în această lună."
              confirmLabel="Redeschide"
              onConfirm={() =>
                router.post("/contabilitate/inchidere/perioada/", {
                  luna_an: lunaAn,
                  inchisa: false,
                })
              }
            />
          ) : (
            <ConfirmButton
              label={
                <>
                  <Lock className="size-4" />
                  Închide luna {lunaAn}
                </>
              }
              title={`Închizi definitiv luna ${lunaAn}?`}
              description="Recomandăm să generezi mai întâi regularizarea TVA și închiderea în 121. Poți redeschide oricând la nevoie."
              confirmLabel="Închide luna"
              onConfirm={() =>
                router.post("/contabilitate/inchidere/perioada/", {
                  luna_an: lunaAn,
                  inchisa: true,
                })
              }
            />
          )}
        </CardHeader>
        {inchisa && (
          <CardContent className="pt-0">
            <Alert className="border-amber-200 bg-amber-50/70 text-xs">
              <AlertDescription>
                Perioada este blocată pentru protecția balanței și a declarațiilor depuse.
              </AlertDescription>
            </Alert>
          </CardContent>
        )}
      </Card>
    </AppLayout>
  )
}
