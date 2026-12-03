import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import {
  Download,
  FileText,
  FolderPlus,
  KeyRound,
  Play,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react"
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
import { PageHeader } from "@/components/PageHeader"
import { StatusBadge, type StatusTone } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDateTime } from "@/lib/format"

interface CerereRow {
  id: number
  tip: string
  tip_display: string
  stare: string
  stare_display: string
  id_solicitare: string
  mesaj: string
  creat_la: string
}

interface MesajRow {
  id: number
  id_mesaj: string
  id_solicitare: string
  tip: string
  data: string
  detalii: string
  has_fisier: boolean
  nume_fisier: string
  is_pdf: boolean
  in_dosar: boolean
}

interface Props {
  agent: {
    hasToken: boolean
    tokenPreview: string
    ultimaActivitate: string | null
  }
  tipuriCereri: [string, string][]
  cereri: CerereRow[]
  mesaje: MesajRow[]
  tip: string
  q: string
  tipuriExistente: string[]
}

const STARE_TONE: Record<string, StatusTone> = {
  asteapta_agent: "warn",
  trimisa: "info",
  finalizata: "ok",
  eroare: "bad",
}

export default function SpvFiscal({
  agent,
  tipuriCereri,
  cereri,
  mesaje,
  tip,
  q,
  tipuriExistente,
}: Props) {
  const [search, setSearch] = useState(q)
  const [tipSel, setTipSel] = useState(tipuriCereri[1]?.[0] || "Situatie Sintetica")

  function applyFilter(nextTip: string, nextQ: string) {
    const params: Record<string, string> = {}
    if (nextTip && nextTip !== "all") params.tip = nextTip
    if (nextQ.trim()) params.q = nextQ.trim()
    router.get("/anaf/spv/", params, { preserveState: true, replace: true })
  }

  function solicita(tipCerere: string) {
    router.post("/anaf/spv/solicita/", { tip: tipCerere, zile: 60 })
  }

  return (
    <AppLayout>
      <Head title="Mesaje & Fișe SPV · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Documente ANAF", href: "/anaf/documente/" },
          { label: "Mesaje & Fișe SPV (Stick USB)" },
        ]}
        title="Mesaje & Fișe SPV (Certificat digital)"
        subtitle="Sincronizare prin serviciul ANAF SPVWS2 (Fișă pe plătitor / ROL, Vector fiscal, Obligații de plată, Recipise, Certificate)."
        actions={
          <>
            <Button variant="outline" asChild>
              <a href="/anaf/spv/agent.zip">
                <Download className="size-4" />
                Descarcă Agent Windows (.zip)
              </a>
            </Button>
            <Button variant="outline" asChild>
              <a href="contaspv://sync">
                <Play className="size-4" />
                Rulează Agentul (1 click)
              </a>
            </Button>
            <Button onClick={() => solicita("sync_mesaje")}>
              <RefreshCw className="size-4" />
              Sincronizează SPV (60 zile)
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-[1fr_380px] items-start">
        {/* Card Agent local */}
        <Card>
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-4">
            <CardTitle className="text-base flex items-center gap-2">
              <ShieldCheck className="size-4 text-primary" />
              Cum funcționează conectarea cu certificatul de pe stick USB
            </CardTitle>
            <StatusBadge tone={agent.ultimaActivitate ? "ok" : agent.hasToken ? "info" : "mute"}>
              {agent.ultimaActivitate
                ? `Activ: ${fmtDateTime(agent.ultimaActivitate)}`
                : agent.hasToken
                  ? `Token activ (${agent.tokenPreview})`
                  : "Neconfigurat"}
            </StatusBadge>
          </CardHeader>
          <CardContent className="pt-4 space-y-3 text-sm">
            <p className="text-muted-foreground text-xs leading-relaxed">
              Spre deosebire de RO e-Factura (OAuth2), serviciul ANAF pentru <strong>Fișa pe plătitor</strong>,{" "}
              <strong>Vector fiscal</strong> și <strong>Mesaje SPV</strong> folosește conexiune{" "}
              <strong>mTLS direct cu certificatul calificat de pe stick-ul USB</strong>.
            </p>
            <ol className="list-decimal pl-5 space-y-1 text-xs text-muted-foreground">
              <li>
                Apasă <strong>Descarcă Agent Windows (.zip)</strong> și dezarhivează într-un folder fix (ex.{" "}
                <code>C:\AgentSPV</code>) — scriptul conține deja adresa serverului și token-ul tău securizat.
              </li>
              <li>
                Rulează o singură dată <strong>Instaleaza_Protocol_Browser.bat</strong> (fără drepturi de admin)
                pentru a activa lansarea cu 1 click din browser (<code>contaspv://</code>).
              </li>
              <li>
                Cu stick-ul USB conectat, apasă <strong>Rulează Agentul (1 click)</strong> aici în browser (sau
                pornește manual <strong>Sincronizeaza_O_Data.bat</strong> / <strong>Porneste_Agent_SPV.bat</strong>).
              </li>
              <li>
                Dacă aplicația este protejată prin <strong>Cloudflare Access</strong>, asigură-te că există o regulă
                de tip <strong>Bypass</strong> pe calea <code>/anaf/spv/agent/*</code> (endpoint-ul folosește propriul
                token Bearer).
              </li>
            </ol>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <ConfirmButton
                size="sm"
                variant="outline"
                label={
                  <>
                    <KeyRound className="size-3.5" />
                    {agent.hasToken ? "Regenerează token agent" : "Generează token agent"}
                  </>
                }
                title="Generezi un token nou pentru Agentul Windows?"
                description="Token-ul vechi va fi revocat și va trebui să redescarci pachetul .zip."
                confirmLabel="Generează token"
                onConfirm={() => router.post("/anaf/spv/token/")}
              />
              <Button size="sm" variant="ghost" asChild>
                <a href="/anaf/spv/agent.zip">Descarcă pachet .zip</a>
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Card Solicitare raport ANAF */}
        <Card>
          <CardHeader className="border-b py-4">
            <CardTitle className="text-base flex items-center gap-2">
              <Send className="size-4" />
              Solicită document din SPV
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-4 space-y-3">
            <Select value={tipSel} onValueChange={setTipSel}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {tipuriCereri.map(([cod, label]) => (
                  <SelectItem key={cod} value={cod}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button className="w-full" onClick={() => solicita(tipSel)}>
              Pune solicitarea în coadă
            </Button>
            <Alert className="bg-muted/40 py-2">
              <AlertDescription className="text-xs text-muted-foreground">
                După trimiterea cererii către ANAF, PDF-ul generat apare în căsuța SPV în câteva minute
                și este descărcat automat de Agent.
              </AlertDescription>
            </Alert>
          </CardContent>
        </Card>
      </div>

      {/* Coadă cereri */}
      {cereri.length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b py-3.5">
            <CardTitle className="text-sm font-semibold">Solicitări recente SPV</CardTitle>
            {cereri.some((c) => c.stare === "asteapta_agent") && (
              <Button size="sm" asChild>
                <a href="contaspv://sync">
                  <Play className="size-3.5" />
                  Execută coada acum (Agent)
                </a>
              </Button>
            )}
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Dată</TableHead>
                  <TableHead>Tip solicitare</TableHead>
                  <TableHead>Stare</TableHead>
                  <TableHead>Detalii / ID ANAF</TableHead>
                  <TableHead className="w-14 text-right"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {cereri.map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      {fmtDateTime(c.creat_la)}
                    </TableCell>
                    <TableCell className="font-medium text-sm">{c.tip_display}</TableCell>
                    <TableCell>
                      <StatusBadge tone={STARE_TONE[c.stare] ?? "mute"}>
                        {c.stare_display}
                      </StatusBadge>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      {c.id_solicitare && <span className="font-mono mr-2">ID: {c.id_solicitare}</span>}
                      {c.mesaj}
                    </TableCell>
                    <TableCell className="text-right">
                      <ConfirmButton
                        size="sm"
                        variant="ghost"
                        destructive
                        label={<Trash2 className="size-3.5 text-destructive" />}
                        title="Ștergi cererea din istoric?"
                        description="Se șterge doar înregistrarea din coada de cereri."
                        confirmLabel="Șterge"
                        onConfirm={() => router.post(`/anaf/spv/cerere/${c.id}/sterge/`)}
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Arhiva mesaje & documente descărcate */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Select value={tip || "all"} onValueChange={(v) => applyFilter(v, search)}>
          <SelectTrigger className="w-64">
            <SelectValue placeholder="Toate tipurile" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Toate tipurile de documente</SelectItem>
            {tipuriExistente.map((t) => (
              <SelectItem key={t} value={t}>
                {t}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            applyFilter(tip || "all", search)
          }}
          className="flex items-center gap-2 w-full sm:w-auto"
        >
          <div className="relative flex-1 sm:w-64">
            <Search className="size-4 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Caută mesaj, detalii, ID…"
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
                <TableHead>Dată</TableHead>
                <TableHead>Tip document</TableHead>
                <TableHead>Detalii SPV</TableHead>
                <TableHead>Fișier</TableHead>
                <TableHead className="text-right">Acțiuni</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {mesaje.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="py-10 text-center text-sm text-muted-foreground">
                    Niciun document SPV sincronizat încă. Descarcă pachetul Agent Windows și pornește-l
                    cu stick-ul USB conectat.
                  </TableCell>
                </TableRow>
              ) : (
                mesaje.map((m) => (
                  <TableRow key={m.id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      {fmtDateTime(m.data)}
                    </TableCell>
                    <TableCell>
                      <StatusBadge tone="info" dot={false}>
                        {m.tip || "MESAJ SPV"}
                      </StatusBadge>
                    </TableCell>
                    <TableCell className="text-sm max-w-[380px]">
                      <div>{m.detalii || "—"}</div>
                      <div className="text-xs text-muted-foreground font-mono">
                        ID: {m.id_mesaj}
                        {m.id_solicitare ? ` · Solicitare: ${m.id_solicitare}` : ""}
                      </div>
                    </TableCell>
                    <TableCell className="text-xs">
                      {m.has_fisier ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                          <FileText className="size-3.5" />
                          {m.nume_fisier || "document"}
                        </span>
                      ) : (
                        <span className="text-muted-foreground">Așteaptă descărcarea…</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        {m.has_fisier && (
                          <>
                            <Button variant="outline" size="sm" asChild>
                              <a
                                href={`/anaf/spv/${m.id}/fisier/`}
                                target="_blank"
                                rel="noreferrer"
                              >
                                <Download className="size-3.5" />
                                Deschide
                              </a>
                            </Button>
                            {m.in_dosar ? (
                              <Button variant="ghost" size="sm" asChild>
                                <Link href="/dosar/">În dosar ✓</Link>
                              </Button>
                            ) : (
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => router.post(`/anaf/spv/${m.id}/in-dosar/`)}
                              >
                                <FolderPlus className="size-3.5" />
                                În dosar
                              </Button>
                            )}
                          </>
                        )}
                      </div>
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
