import { Head, router, useForm } from "@inertiajs/react"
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
import { FormField } from "@/components/FormField"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"

interface Props {
  reguli: {
    id: number
    camp_display: string
    contine: string
    actiune_display: string
    nota: string
  }[]
  initial: {
    camp: string
    contine: string
    actiune: string
    nota: string
  }
  errors: Record<string, string>
  choices: {
    campuri: [string, string][]
    actiuni: [string, string][]
  }
}

export default function Reguli({ reguli, initial, errors: serverErrors, choices }: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post("/banca/reguli/")
  }

  return (
    <AppLayout>
      <Head title="Reguli bancare · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Extrase bancare", href: "/banca/" },
          { label: "Reguli" },
        ]}
        title="Reguli de clasificare"
        subtitle="Tranzacții care nu au nevoie de factură: comisioane și transferuri între conturile proprii se clasifică automat. Aici adaugi regulile tale (ex. plăți către Trezorerie, avansuri către asociat)."
        actions={
          <Button onClick={() => router.post("/banca/reguli/aplica/")}>
            Aplică regulile acum
          </Button>
        }
      />

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Câmp</TableHead>
                <TableHead>Conține</TableHead>
                <TableHead>Acțiune</TableHead>
                <TableHead>Notă</TableHead>
                <TableHead className="px-5 text-right"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {reguli.length > 0 ? (
                reguli.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="px-5">{r.camp_display}</TableCell>
                    <TableCell className="font-semibold">{r.contine}</TableCell>
                    <TableCell>{r.actiune_display}</TableCell>
                    <TableCell>{r.nota}</TableCell>
                    <TableCell className="px-5 text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => router.post(`/banca/reguli/${r.id}/sterge/`)}
                      >
                        Șterge
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={5} className="px-5 py-8 text-center text-muted-foreground">
                    Nicio regulă proprie. Regulile încorporate (comisioane, transferuri între
                    conturile proprii) rulează oricum.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Adaugă o regulă</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <FormField id="camp" label="Câmp" required error={allErrors.camp}>
                <Select value={data.camp} onValueChange={(v) => setData("camp", v)}>
                  <SelectTrigger id="camp">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.campuri.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="contine" label="Conține" required error={allErrors.contine}>
                <Input
                  id="contine"
                  value={data.contine}
                  onChange={(e) => setData("contine", e.target.value)}
                  required
                />
              </FormField>

              <FormField id="actiune" label="Acțiune" required error={allErrors.actiune}>
                <Select value={data.actiune} onValueChange={(v) => setData("actiune", v)}>
                  <SelectTrigger id="actiune">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {choices.actiuni.map(([k, v]) => (
                      <SelectItem key={k} value={k}>
                        {v}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FormField>

              <FormField id="nota" label="Notă" error={allErrors.nota}>
                <Input
                  id="nota"
                  value={data.nota}
                  onChange={(e) => setData("nota", e.target.value)}
                />
              </FormField>
            </div>
            <Button type="submit" disabled={processing}>
              Adaugă
            </Button>
          </form>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
