import { Head, Link, useForm } from "@inertiajs/react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"

interface Props {
  persoana: { id: number; nume: string } | null
  initial: {
    nume: string
    roluri: string
    alias: string
    iban: string
    activ: boolean
  }
  errors: Record<string, string>
}

export default function Form({ persoana, initial, errors: serverErrors }: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post(persoana ? `/persoane/${persoana.id}/edit/` : "/persoane/noua/")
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
      />

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id="nume" label="Nume" required error={allErrors.nume}>
                <Input
                  id="nume"
                  value={data.nume}
                  onChange={(e) => setData("nume", e.target.value)}
                  required
                />
              </FormField>

              <FormField id="roluri" label="Roluri" error={allErrors.roluri}>
                <Input
                  id="roluri"
                  value={data.roluri}
                  onChange={(e) => setData("roluri", e.target.value)}
                />
              </FormField>

              <FormField
                id="alias"
                label="Variante de nume în extrase"
                error={allErrors.alias}
                className="sm:col-span-2"
              >
                <Textarea
                  id="alias"
                  rows={3}
                  value={data.alias}
                  onChange={(e) => setData("alias", e.target.value)}
                />
              </FormField>

              <FormField
                id="iban"
                label="IBAN-uri personale"
                error={allErrors.iban}
                className="sm:col-span-2"
              >
                <Textarea
                  id="iban"
                  rows={2}
                  value={data.iban}
                  onChange={(e) => setData("iban", e.target.value)}
                />
              </FormField>

              <div className="flex items-center gap-2">
                <Checkbox
                  id="activ"
                  checked={data.activ}
                  onCheckedChange={(c) => setData("activ", c === true)}
                />
                <Label htmlFor="activ" className="cursor-pointer font-normal">
                  Activ
                </Label>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={processing}>
                {processing ? "Se salvează…" : "Salvează"}
              </Button>
              <Button variant="outline" asChild>
                <Link href="/persoane/">Anulează</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
