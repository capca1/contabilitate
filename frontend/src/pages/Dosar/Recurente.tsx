import { Head, Link, router, useForm } from "@inertiajs/react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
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
  recurente: { id: number; partener: string; cif: string; descriere: string }[]
  initial: { partener: string; cif: string; descriere: string }
  errors: Record<string, string>
}

export default function Recurente({ recurente, initial, errors: serverErrors }: Props) {
  const { data, setData, post, processing, errors } = useForm(initial)
  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post("/dosar/recurente/")
  }

  return (
    <AppLayout>
      <Head title="Documente recurente · Contabilitate" />
      <PageHeader
        crumbs={[
          { label: "Dosar contabil", href: "/dosar/" },
          { label: "Documente recurente" },
        ]}
        title="Documente recurente"
        subtitle="Furnizori de la care aștepți un document în fiecare lună (abonamente, chirie, contabil). Dacă luna trece fără document de la ei, apare ca lipsă în dosar."
      />

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Furnizor</TableHead>
                <TableHead>CUI</TableHead>
                <TableHead>Descriere</TableHead>
                <TableHead className="px-5 text-right"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {recurente.length > 0 ? (
                recurente.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="px-5 font-semibold">{r.partener}</TableCell>
                    <TableCell>{r.cif}</TableCell>
                    <TableCell>{r.descriere}</TableCell>
                    <TableCell className="px-5 text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => router.post(`/dosar/recurente/${r.id}/sterge/`)}
                      >
                        Șterge
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={4} className="px-5 py-8 text-center text-muted-foreground">
                    Nicio regulă încă.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Adaugă un document recurent</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <FormField id="partener" label="Partener" required error={allErrors.partener}>
                <Input
                  id="partener"
                  value={data.partener}
                  onChange={(e) => setData("partener", e.target.value)}
                  required
                />
              </FormField>
              <FormField id="cif" label="CUI furnizor" error={allErrors.cif}>
                <Input
                  id="cif"
                  value={data.cif}
                  onChange={(e) => setData("cif", e.target.value)}
                />
              </FormField>
              <FormField id="descriere" label="Descriere" error={allErrors.descriere}>
                <Input
                  id="descriere"
                  value={data.descriere}
                  onChange={(e) => setData("descriere", e.target.value)}
                />
              </FormField>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={processing}>
                Adaugă
              </Button>
              <Button variant="outline" asChild>
                <Link href="/dosar/">Înapoi la dosar</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
