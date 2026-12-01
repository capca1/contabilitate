import { Head, Link, useForm } from "@inertiajs/react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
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
  cont: { id: number; banca_display: string; iban_scurt: string } | null
  initial: {
    banca: string
    iban: string
    moneda: string
    denumire: string
    activ: boolean
  }
  errors: Record<string, string>
  banci: [string, string][]
}

export default function ContForm({ cont, initial, errors: serverErrors, banci }: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post(cont ? `/banca/conturi/${cont.id}/` : "/banca/conturi/nou/")
  }

  return (
    <AppLayout>
      <Head title="Cont bancar · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Extrase bancare", href: "/banca/" },
          { label: cont ? cont.iban_scurt : "Cont nou" },
        ]}
        title={cont ? cont.banca_display : "Cont bancar nou"}
      />

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <FormField id="banca" label="Bancă" required error={allErrors.banca}>
                <Select value={data.banca} onValueChange={(v) => setData("banca", v)}>
                  <SelectTrigger id="banca">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {banci.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="iban" label="IBAN" required error={allErrors.iban}>
                <Input
                  id="iban"
                  value={data.iban}
                  onChange={(e) => setData("iban", e.target.value)}
                  required
                />
              </FormField>

              <FormField id="moneda" label="Monedă" required error={allErrors.moneda}>
                <Input
                  id="moneda"
                  maxLength={3}
                  value={data.moneda}
                  onChange={(e) => setData("moneda", e.target.value.toUpperCase())}
                  required
                />
              </FormField>

              <FormField id="denumire" label="Denumire" error={allErrors.denumire}>
                <Input
                  id="denumire"
                  value={data.denumire}
                  onChange={(e) => setData("denumire", e.target.value)}
                />
              </FormField>

              <div className="flex items-center gap-2 pt-5">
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
                <Link href="/banca/">Anulează</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
