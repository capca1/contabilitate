import { useState } from "react"
import { Head, Link, useForm } from "@inertiajs/react"
import { Loader2, Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"

interface Props {
  client: { id: number; denumire: string } | null
  initial: {
    tip: string
    denumire: string
    cif: string
    platitor_tva: boolean
    reg_com: string
    adresa: string
    oras: string
    judet: string
    tara: string
    email: string
    telefon: string
  }
  errors: Record<string, string>
  choices: {
    tipuri: [string, string][]
    judete: [string, string][]
  }
}

export default function ClientForm({ client, initial, errors: serverErrors, choices }: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const [cautaCif, setCautaCif] = useState("")
  const [cautaStare, setCautaStare] = useState("")
  const [cautareLoading, setCautareLoading] = useState(false)

  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  async function runLookup() {
    const cif = (cautaCif.trim() || data.cif || "").trim()
    if (!cif) {
      setCautaStare("Introdu CUI-ul.")
      return
    }
    setCautareLoading(true)
    setCautaStare("Se caută…")
    try {
      const r = await fetch(`/clienti/cauta/?cif=${encodeURIComponent(cif)}`, {
        credentials: "same-origin",
      })
      const j = await r.json()
      if (!j.ok || !j.gasit) {
        setCautaStare(j.eroare || "Negăsit.")
        return
      }
      const d = j.date || {}
      setData((prev) => ({
        ...prev,
        tip: "juridica",
        denumire: d.denumire || prev.denumire,
        cif: d.cif || prev.cif,
        reg_com: d.reg_com || prev.reg_com,
        adresa: d.adresa || prev.adresa,
        oras: d.oras || prev.oras,
        judet: d.judet || prev.judet,
        tara: d.tara || prev.tara,
        platitor_tva: !!d.platitor_tva,
      }))
      setCautaStare(
        "Completat din registre" +
          (d.inactiv ? " — ATENȚIE: contribuabil INACTIV" : "") +
          (d.ro_efactura === false ? " (nu e înrolat în RO e-Factura)" : "") +
          ". Verifică datele înainte de salvare."
      )
    } catch {
      setCautaStare("Serviciul nu răspunde.")
    } finally {
      setCautareLoading(false)
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post(client ? `/clienti/${client.id}/` : "/clienti/nou/")
  }

  return (
    <AppLayout>
      <Head title={`${client ? client.denumire : "Client nou"} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Clienți", href: "/clienti/" },
          { label: client ? client.denumire : "Client nou" },
        ]}
        title={client ? client.denumire : "Client nou"}
      />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Preia datele din registre</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <Input
              className="max-w-[360px]"
              value={cautaCif}
              onChange={(e) => setCautaCif(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault()
                  runLookup()
                }
              }}
              placeholder="CUI (ex. 18595092) sau cod TVA UE (ex. DE123456789)"
              aria-label="CUI de căutat"
            />
            <Button type="button" variant="outline" onClick={runLookup} disabled={cautareLoading}>
              {cautareLoading ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Search className="size-4" />
              )}
              Preia din ANAF / VIES
            </Button>
          </div>
          {cautaStare && (
            <p className="text-xs text-muted-foreground" role="status">
              {cautaStare}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <FormField id="tip" label="Tip" required error={allErrors.tip}>
                <Select value={data.tip} onValueChange={(v) => setData("tip", v)}>
                  <SelectTrigger id="tip">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.tipuri.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="denumire" label="Denumire" required error={allErrors.denumire}>
                <Input
                  id="denumire"
                  value={data.denumire}
                  onChange={(e) => setData("denumire", e.target.value)}
                  required
                />
              </FormField>

              <FormField id="cif" label="CUI / CNP" error={allErrors.cif}>
                <Input
                  id="cif"
                  value={data.cif}
                  onChange={(e) => setData("cif", e.target.value)}
                />
              </FormField>

              <div className="flex items-center gap-2 pt-5">
                <Checkbox
                  id="platitor_tva"
                  checked={data.platitor_tva}
                  onCheckedChange={(c) => setData("platitor_tva", c === true)}
                />
                <Label htmlFor="platitor_tva" className="cursor-pointer font-normal">
                  Plătitor de TVA
                </Label>
              </div>

              <FormField id="reg_com" label="Reg. com." error={allErrors.reg_com}>
                <Input
                  id="reg_com"
                  value={data.reg_com}
                  onChange={(e) => setData("reg_com", e.target.value)}
                />
              </FormField>

              <FormField id="adresa" label="Adresă" required error={allErrors.adresa}>
                <Input
                  id="adresa"
                  value={data.adresa}
                  onChange={(e) => setData("adresa", e.target.value)}
                  required
                />
              </FormField>

              <FormField
                id="oras"
                label="Localitate"
                required
                hint="București: SECTOR1…SECTOR6"
                error={allErrors.oras}
              >
                <Input
                  id="oras"
                  value={data.oras}
                  onChange={(e) => setData("oras", e.target.value)}
                  required
                />
              </FormField>

              <FormField id="judet" label="Județ" required error={allErrors.judet}>
                <Select value={data.judet} onValueChange={(v) => setData("judet", v)}>
                  <SelectTrigger id="judet">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.judete.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="tara" label="Țară" required error={allErrors.tara}>
                <Input
                  id="tara"
                  maxLength={2}
                  value={data.tara}
                  onChange={(e) => setData("tara", e.target.value.toUpperCase())}
                  required
                />
              </FormField>

              <FormField id="email" label="E-mail" error={allErrors.email}>
                <Input
                  id="email"
                  type="email"
                  value={data.email}
                  onChange={(e) => setData("email", e.target.value)}
                />
              </FormField>

              <FormField id="telefon" label="Telefon" error={allErrors.telefon}>
                <Input
                  id="telefon"
                  type="tel"
                  value={data.telefon}
                  onChange={(e) => setData("telefon", e.target.value)}
                />
              </FormField>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={processing}>
                {processing ? "Se salvează…" : "Salvează"}
              </Button>
              <Button variant="outline" asChild>
                <Link href="/clienti/">Anulează</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
