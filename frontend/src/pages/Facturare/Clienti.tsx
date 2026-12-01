import { useState } from "react"
import { Head, Link, router } from "@inertiajs/react"
import { Plus, Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PageHeader } from "@/components/PageHeader"
import { AppLayout } from "@/layouts/AppLayout"

interface ClientRow {
  id: number
  denumire: string
  cif_tva: string
  oras: string
  tip_display: string
}

export default function Clienti({
  clienti,
  q: initialQ,
}: {
  clienti: ClientRow[]
  q: string
}) {
  const [q, setQ] = useState(initialQ)

  function handleSearch(e: React.FormEvent) {
    e.preventDefault()
    router.get("/clienti/", q ? { q } : {}, { preserveState: true })
  }

  return (
    <AppLayout>
      <Head title="Clienți · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Facturare" }, { label: "Clienți" }]}
        title="Clienți"
        actions={
          <Button asChild>
            <Link href="/clienti/nou/">
              <Plus className="size-4" />
              Client nou
            </Link>
          </Button>
        }
      />

      <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Denumire sau CUI"
            aria-label="Căutare"
            className="pl-9 bg-card"
          />
        </div>
        <Button type="submit" variant="outline">
          Caută
        </Button>
      </form>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Denumire</TableHead>
                <TableHead>CUI / CNP</TableHead>
                <TableHead>Localitate</TableHead>
                <TableHead className="px-5">Tip</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {clienti.length > 0 ? (
                clienti.map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="px-5">
                      <Link
                        href={`/clienti/${c.id}/`}
                        className="font-semibold text-primary hover:underline"
                      >
                        {c.denumire}
                      </Link>
                    </TableCell>
                    <TableCell>{c.cif_tva || "—"}</TableCell>
                    <TableCell>{c.oras}</TableCell>
                    <TableCell className="px-5">{c.tip_display}</TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={4} className="px-5 py-8 text-center text-muted-foreground">
                    Niciun client încă. Adaugă primul client cu preluare automată din ANAF.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AppLayout>
  )
}
