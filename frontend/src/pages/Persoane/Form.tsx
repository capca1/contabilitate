import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Briefcase, Building2, ShieldCheck } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"

interface RolConfig {
  activ: boolean
  data_inceput: string
  data_sfarsit: string
  nr_contract: string
  functie: string
  remuneratie_bruta: string
  functie_de_baza: boolean
  procent_participare: string
  capital_subscris: string
  observatii: string
}

interface Props {
  persoana: { id: number; nume: string } | null
  initial: {
    nume: string
    cnp: string
    alias: string
    iban: string
    activ: boolean
    roluri_config: Record<string, RolConfig>
  }
  roluriMeta: { cod: string; eticheta: string }[]
  errors: Record<string, string>
}

const ROL_DESCRIPTIONS: Record<string, { desc: string; icon: typeof Briefcase }> = {
  salariat: {
    desc: "Contract individual de muncă (CIM) — conturi 421, 425, 542, contribuții CAS/CASS/CAM.",
    icon: Briefcase,
  },
  administrator: {
    desc: "Contract de mandat — remunerație asimilată salariilor (421.MANDAT) și avansuri (542).",
    icon: ShieldCheck,
  },
  asociat: {
    desc: "Calitate de asociat — creditări/rambursări (4551), dobânzi (4558), dividende (457), capital (456).",
    icon: Building2,
  },
}

export default function Form({ persoana, initial, roluriMeta, errors }: Props) {
  const [data, setData] = useState(initial)
  const [processing, setProcessing] = useState(false)

  function updateRol(cod: string, patch: Partial<RolConfig>) {
    setData((prev) => ({
      ...prev,
      roluri_config: {
        ...prev.roluri_config,
        [cod]: {
          ...prev.roluri_config[cod],
          ...patch,
        },
      },
    }))
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setProcessing(true)
    router.post(
      persoana ? `/persoane/${persoana.id}/edit/` : "/persoane/noua/",
      data as never,
      { onFinish: () => setProcessing(false) }
    )
  }

  return (
    <AppLayout>
      <Head title={`${persoana ? persoana.nume : "Persoană nouă"} · Contabilitate`} />
      <PageHeader
        crumbs={[
          { label: "Decontări persoane", href: "/persoane/" },
          { label: persoana ? persoana.nume : "Persoană nouă" },
        ]}
        title={persoana ? persoana.nume : "Persoană nouă"}
        subtitle="Definește identitatea persoanei și rolurile active în firmă; conturile contabile și obligațiile se activează automat pe baza rolurilor."
      />

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Date de identificare & recunoaștere în extrase</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id="nume" label="Nume complet" required error={errors.nume}>
                <Input
                  id="nume"
                  value={data.nume}
                  onChange={(e) => setData((p) => ({ ...p, nume: e.target.value }))}
                  required
                />
              </FormField>

              <FormField
                id="cnp"
                label="CNP / NIF"
                error={errors.cnp}
                hint="Opțional — folosit pentru state salarii, D112, D205 și contracte."
              >
                <Input
                  id="cnp"
                  value={data.cnp}
                  onChange={(e) => setData((p) => ({ ...p, cnp: e.target.value }))}
                  placeholder="13 cifre"
                />
              </FormField>

              <FormField
                id="alias"
                label="Variante de nume în extrasele bancare"
                error={errors.alias}
                hint="Câte o variantă pe linie (ex. nume scurtat din Revolut / BT)."
              >
                <Textarea
                  id="alias"
                  rows={3}
                  value={data.alias}
                  onChange={(e) => setData((p) => ({ ...p, alias: e.target.value }))}
                />
              </FormField>

              <FormField
                id="iban"
                label="IBAN-uri personale"
                error={errors.iban}
                hint="Câte un IBAN pe linie; ajută la potrivirea automată din extrase."
              >
                <Textarea
                  id="iban"
                  rows={3}
                  value={data.iban}
                  onChange={(e) => setData((p) => ({ ...p, iban: e.target.value }))}
                />
              </FormField>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <Checkbox
                id="activ"
                checked={data.activ}
                onCheckedChange={(c) => setData((p) => ({ ...p, activ: c === true }))}
              />
              <Label htmlFor="activ" className="cursor-pointer font-normal">
                Persoană activă în recunoașterea automată din extrase
              </Label>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Roluri în cadrul firmei</CardTitle>
            <p className="text-xs text-muted-foreground">
              O persoană poate avea unul sau mai multe roluri simultan. Fiecare rol activează propriile
              conturi și note contabile.
            </p>
          </CardHeader>
          <CardContent className="space-y-4">
            {roluriMeta.map(({ cod, eticheta }) => {
              const cfg = data.roluri_config[cod]
              if (!cfg) return null
              const meta = ROL_DESCRIPTIONS[cod]
              const Icon = meta?.icon || Briefcase

              return (
                <div
                  key={cod}
                  className={`rounded-lg border p-4 transition-colors ${
                    cfg.activ ? "border-primary/40 bg-primary/[0.02]" : "bg-muted/20"
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <Checkbox
                      id={`rol-${cod}`}
                      checked={cfg.activ}
                      onCheckedChange={(c) => updateRol(cod, { activ: c === true })}
                      className="mt-1"
                    />
                    <div className="flex-1 space-y-3">
                      <div>
                        <Label
                          htmlFor={`rol-${cod}`}
                          className="text-sm font-semibold flex items-center gap-2 cursor-pointer"
                        >
                          <Icon className="size-4 text-primary" />
                          {eticheta}
                        </Label>
                        {meta && <p className="text-xs text-muted-foreground mt-0.5">{meta.desc}</p>}
                      </div>

                      {cfg.activ && (
                        <div className="grid gap-3 sm:grid-cols-3 pt-1">
                          {(cod === "salariat" || cod === "administrator") && (
                            <>
                              <FormField
                                id={`${cod}-nr`}
                                label={cod === "salariat" ? "Nr. CIM" : "Nr. contract mandat"}
                              >
                                <Input
                                  id={`${cod}-nr`}
                                  value={cfg.nr_contract}
                                  onChange={(e) => updateRol(cod, { nr_contract: e.target.value })}
                                  placeholder="ex. 12 / 01.03.2026"
                                />
                              </FormField>
                              <FormField id={`${cod}-functie`} label="Funcție / Calitate">
                                <Input
                                  id={`${cod}-functie`}
                                  value={cfg.functie}
                                  onChange={(e) => updateRol(cod, { functie: e.target.value })}
                                  placeholder={
                                    cod === "salariat" ? "ex. Consultant" : "ex. Administrator"
                                  }
                                />
                              </FormField>
                              <FormField
                                id={`${cod}-brut`}
                                label={
                                  cod === "salariat"
                                    ? "Salariu brut lunar (RON)"
                                    : "Indemnizație brută lunară (RON)"
                                }
                              >
                                <Input
                                  id={`${cod}-brut`}
                                  inputMode="decimal"
                                  value={cfg.remuneratie_bruta}
                                  onChange={(e) =>
                                    updateRol(cod, { remuneratie_bruta: e.target.value })
                                  }
                                  placeholder="ex. 4500"
                                />
                              </FormField>
                            </>
                          )}

                          {cod === "asociat" && (
                            <>
                              <FormField id={`${cod}-proc`} label="Participare (%)">
                                <Input
                                  id={`${cod}-proc`}
                                  inputMode="decimal"
                                  value={cfg.procent_participare}
                                  onChange={(e) =>
                                    updateRol(cod, { procent_participare: e.target.value })
                                  }
                                  placeholder="ex. 100"
                                />
                              </FormField>
                              <FormField id={`${cod}-cap`} label="Capital subscris (RON)">
                                <Input
                                  id={`${cod}-cap`}
                                  inputMode="decimal"
                                  value={cfg.capital_subscris}
                                  onChange={(e) =>
                                    updateRol(cod, { capital_subscris: e.target.value })
                                  }
                                  placeholder="ex. 200"
                                />
                              </FormField>
                            </>
                          )}

                          <FormField id={`${cod}-start`} label="Dată început">
                            <Input
                              id={`${cod}-start`}
                              type="date"
                              value={cfg.data_inceput}
                              onChange={(e) => updateRol(cod, { data_inceput: e.target.value })}
                            />
                          </FormField>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>

        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={processing}>
            {processing ? "Se salvează…" : "Salvează persoana și rolurile"}
          </Button>
          <Button variant="outline" asChild>
            <Link href={persoana ? `/persoane/${persoana.id}/` : "/persoane/"}>Anulează</Link>
          </Button>
        </div>
      </form>
    </AppLayout>
  )
}
