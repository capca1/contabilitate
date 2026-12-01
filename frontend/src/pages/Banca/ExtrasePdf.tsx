import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Upload } from "lucide-react"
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
import { StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"

interface Celula {
  cont_banca: string
  iban_scurt: string
  moneda: string
  nr: number
  pdf: {
    id: number
    nume_original: string
    verificare: string
    verificare_display: string
    mesaj: string
  } | null
}

interface Props {
  randuri: { luna_label: string; celule: Celula[] }[]
  conturi: { id: string; label: string }[]
}

export default function ExtrasePdf({ randuri, conturi }: Props) {
  const [files, setFiles] = useState<FileList | null>(null)
  const [cont, setCont] = useState("")
  const [luna, setLuna] = useState("")
  const [uploading, setUploading] = useState(false)

  function handleUpload(e: React.FormEvent) {
    e.preventDefault()
    if (!files || files.length === 0) return
    const fd = new FormData()
    for (const f of Array.from(files)) {
      fd.append("fisiere", f)
    }
    if (cont) fd.append("cont", cont)
    if (luna) fd.append("luna", luna)
    router.post("/banca/extrase-pdf/", fd, {
      forceFormData: true,
      onStart: () => setUploading(true),
      onFinish: () => {
        setUploading(false)
        setFiles(null)
      },
    })
  }

  return (
    <AppLayout>
      <Head title="Extrase PDF · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Bani" },
          { label: "Extrase bancare", href: "/banca/" },
          { label: "Extrase PDF" },
        ]}
        title="Extrase PDF pentru dosar"
        subtitle="PDF-ul oficial al băncii, pe cont și lună. Intră în dosarul lunar împreună cu CSV-ul tranzacțiilor și documentele asociate."
        actions={
          <Button variant="outline" asChild>
            <Link href="/banca/">Înapoi la extrase</Link>
          </Button>
        }
      />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Încarcă extrase PDF</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-3">
            <Input
              type="file"
              accept=".pdf,application/pdf"
              multiple
              required
              aria-label="Fișiere PDF"
              className="max-w-[360px] cursor-pointer"
              onChange={(e) => setFiles(e.target.files)}
            />
            <Select
              value={cont || "__auto__"}
              onValueChange={(v) => setCont(v === "__auto__" ? "" : v)}
            >
              <SelectTrigger className="w-[260px]" aria-label="Cont">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="__auto__">Cont: recunoaște automat</SelectItem>
                {conturi.map((c) => (
                  <SelectItem key={c.id} value={c.id}>
                    {c.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Input
              type="month"
              value={luna}
              onChange={(e) => setLuna(e.target.value)}
              aria-label="Luna"
              className="w-[170px]"
            />
            <Button type="submit" disabled={uploading || !files || files.length === 0}>
              <Upload className="size-4" />
              {uploading ? "Se încarcă…" : "Încarcă"}
            </Button>
          </form>
          <p className="text-xs text-muted-foreground">
            Contul și luna se citesc din PDF (IBAN și perioadă). Dacă nu sunt recunoscute,
            alege-le aici. Soldul final din PDF se compară cu cel din CSV.
          </p>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {randuri.map((r) => (
          <Card key={r.luna_label} className="overflow-hidden">
            <CardHeader className="border-b py-4">
              <CardTitle className="text-base capitalize">{r.luna_label}</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-5">Cont</TableHead>
                    <TableHead className="text-right">Tranzacții CSV</TableHead>
                    <TableHead>Extras PDF</TableHead>
                    <TableHead className="px-5 text-right"></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {r.celule.map((c, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="px-5 font-semibold">
                        <span>{c.cont_banca}</span>{" "}
                        <span className="font-mono text-xs font-normal">{c.iban_scurt}</span>{" "}
                        <StatusBadge tone="mute" dot={false}>
                          {c.moneda}
                        </StatusBadge>
                      </TableCell>
                      <TableCell className="text-right">{c.nr}</TableCell>
                      <TableCell>
                        {c.pdf ? (
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <a
                                href={`/banca/extrase-pdf/${c.pdf.id}/`}
                                className="text-primary hover:underline"
                              >
                                {c.pdf.nume_original}
                              </a>
                              <StatusBadge
                                tone={
                                  c.pdf.verificare === "ok"
                                    ? "ok"
                                    : c.pdf.verificare === "neconcordant"
                                      ? "bad"
                                      : "mute"
                                }
                              >
                                {c.pdf.verificare_display}
                              </StatusBadge>
                            </div>
                            {c.pdf.mesaj && (
                              <div className="text-xs text-muted-foreground">{c.pdf.mesaj}</div>
                            )}
                          </div>
                        ) : (
                          <StatusBadge tone="bad">lipsește</StatusBadge>
                        )}
                      </TableCell>
                      <TableCell className="px-5 text-right">
                        {c.pdf && (
                          <ConfirmButton
                            label="Șterge"
                            title="Ștergi acest extras PDF?"
                            description="Fișierul va fi eliminat din dosarul lunii."
                            confirmLabel="Șterge"
                            destructive
                            variant="outline"
                            size="sm"
                            onConfirm={() =>
                              router.post(`/banca/extrase-pdf/${c.pdf!.id}/sterge/`)
                            }
                          />
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        ))}
      </div>
    </AppLayout>
  )
}
