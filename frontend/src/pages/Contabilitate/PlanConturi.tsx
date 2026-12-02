import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { BookOpen, Plus, Search, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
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

interface ContRow {
  id: number
  cod: string
  denumire: string
  clasa: number
  tip: string
  tip_display: string
  este_comun: boolean
  este_sistem: boolean
  parinte_cod: string | null
}

interface Props {
  conturi: ContRow[]
  parinti: { id: number; cod: string; denumire: string; tip: string }[]
  clase: [string, string][]
  tipuri: [string, string][]
  q: string
  clasa: string
  stat: { total: number; comune: number; analitice: number }
}

export default function PlanConturi({
  conturi,
  parinti,
  clase,
  tipuri,
  q,
  clasa,
  stat,
}: Props) {
  const [search, setSearch] = useState(q)
  const [open, setOpen] = useState(false)
  const [parinteId, setParinteId] = useState("__none__")
  const [cod, setCod] = useState("")
  const [denumire, setDenumire] = useState("")
  const [tip, setTip] = useState("B")

  function filterPlan(nextClasa: string, nextQ: string) {
    const params: Record<string, string> = {}
    if (nextClasa && nextClasa !== "all") params.clasa = nextClasa
    if (nextQ.trim()) params.q = nextQ.trim()
    router.get("/contabilitate/plan/", params, { preserveState: true, replace: true })
  }

  function handleParentChange(val: string) {
    setParinteId(val)
    if (val !== "__none__") {
      const p = parinti.find((x) => String(x.id) === val)
      if (p) {
        setTip(p.tip)
        if (!cod || !cod.startsWith(`${p.cod}.`)) {
          setCod(`${p.cod}.`)
        }
      }
    }
  }

  function submitAnalitic(e: React.FormEvent) {
    e.preventDefault()
    router.post(
      "/contabilitate/plan/analitic/",
      {
        parinte_id: parinteId === "__none__" ? null : Number(parinteId),
        cod,
        denumire,
        tip,
      },
      {
        onSuccess: () => {
          setOpen(false)
          setParinteId("__none__")
          setCod("")
          setDenumire("")
          setTip("B")
        },
      }
    )
  }

  return (
    <AppLayout>
      <Head title="Plan de conturi · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Contabilitate" }, { label: "Plan de conturi" }]}
        title="Plan de conturi"
        subtitle="Planul de conturi general OMFP 1802/2014 (comun tuturor firmelor) completat cu analiticele proprii ale firmei active."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="size-4" />
                Cont analitic
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Adaugă cont analitic propriu</DialogTitle>
              </DialogHeader>
              <form onSubmit={submitAnalitic} className="space-y-4">
                <FormField
                  id="parinte"
                  label="Cont sintetic părinte (opțional)"
                  hint="Alege contul sintetic comun din care derivă (ex. 5121, 4551, 401)."
                >
                  <Select value={parinteId} onValueChange={handleParentChange}>
                    <SelectTrigger id="parinte">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none__">— Fără părinte / cont de sine stătător —</SelectItem>
                      {parinti.map((p) => (
                        <SelectItem key={p.id} value={String(p.id)}>
                          {p.cod} — {p.denumire}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>

                <div className="grid gap-4 sm:grid-cols-2">
                  <FormField id="a-cod" label="Simbol cont" required hint="Ex. 5121.BT sau 4551.DAN">
                    <Input
                      id="a-cod"
                      value={cod}
                      onChange={(e) => setCod(e.target.value)}
                      required
                    />
                  </FormField>
                  <FormField id="a-tip" label="Tip cont" required>
                    <Select value={tip} onValueChange={setTip}>
                      <SelectTrigger id="a-tip">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {tipuri.map(([k, v]) => (
                          <SelectItem key={k} value={k}>
                            {v} ({k})
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormField>
                </div>

                <FormField id="a-den" label="Denumire cont" required>
                  <Input
                    id="a-den"
                    value={denumire}
                    onChange={(e) => setDenumire(e.target.value)}
                    placeholder="Ex. Banca Transilvania RON"
                    required
                  />
                </FormField>

                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setOpen(false)}>
                    Anulează
                  </Button>
                  <Button type="submit">Creează analitic</Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total conturi active" value={stat.total} icon={BookOpen} />
        <KpiCard
          label="Plan general OMFP (comun)"
          value={stat.comune}
          description="partajat între toate firmele"
        />
        <KpiCard
          label="Analitice proprii firmei"
          value={stat.analitice}
          tone={stat.analitice > 0 ? "accent" : "default"}
          description="vizibile exclusiv în firma activă"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="w-full sm:w-80">
          <Select value={clasa || "all"} onValueChange={(v) => filterPlan(v, search)}>
            <SelectTrigger aria-label="Filtrează după clasă">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Toate clasele (1–7)</SelectItem>
              {clase.map(([k, v]) => (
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
            filterPlan(clasa || "all", search)
          }}
          className="flex items-center gap-2 w-full sm:w-auto"
        >
          <div className="relative flex-1 sm:w-64">
            <Search className="size-4 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Caută simbol sau denumire…"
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
                <TableHead className="w-32">Simbol</TableHead>
                <TableHead>Denumire cont</TableHead>
                <TableHead className="w-28">Tip</TableHead>
                <TableHead className="w-36">Nivel</TableHead>
                <TableHead className="text-right w-40">Acțiuni</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {conturi.map((c) => (
                <TableRow key={c.id}>
                  <TableCell className="font-mono font-semibold">
                    <Link
                      href={`/contabilitate/fisa/${encodeURIComponent(c.cod)}/`}
                      className="text-primary hover:underline"
                    >
                      {c.cod}
                    </Link>
                  </TableCell>
                  <TableCell>{c.denumire}</TableCell>
                  <TableCell>
                    <StatusBadge tone="mute" dot={false}>
                      {c.tip_display}
                    </StatusBadge>
                  </TableCell>
                  <TableCell>
                    {c.este_comun ? (
                      <StatusBadge tone="info" dot={false}>
                        OMFP Comun
                      </StatusBadge>
                    ) : (
                      <StatusBadge tone="ok" dot={false}>
                        Analitic firmă
                      </StatusBadge>
                    )}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      <Button variant="ghost" size="sm" asChild>
                        <Link href={`/contabilitate/fisa/${encodeURIComponent(c.cod)}/`}>
                          Fișă
                        </Link>
                      </Button>
                      {!c.este_comun && (
                        <ConfirmButton
                          size="sm"
                          variant="ghost"
                          destructive
                          label={<Trash2 className="size-3.5 text-destructive" />}
                          title={`Ștergi analiticul ${c.cod}?`}
                          description="Contul analitic va fi șters dacă nu are solduri sau note contabile."
                          confirmLabel="Șterge"
                          onConfirm={() => router.post(`/contabilitate/plan/${c.id}/sterge/`)}
                        />
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
