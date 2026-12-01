import { useState } from "react"
import { Head, router, usePage } from "@inertiajs/react"
import { AlertTriangle, KeyRound, RefreshCw, ShieldCheck } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
import { mapDjangoBadgeTone, StatusBadge } from "@/components/StatusBadge"
import { AppLayout } from "@/layouts/AppLayout"
import { fmtDate } from "@/lib/format"
import type { SharedPageProps } from "@/types/inertia"

interface Legatura {
  id: number
  serial_certificat: string
  badge: [string, string]
  avertizare: [string, string] | null
  badge_acces: [string, string]
  refresh_expira_la: string | null
}

interface OAuthAppOption {
  id: number
  label: string
}

export default function Conectare({
  legaturi,
  oauth_apps,
}: {
  legaturi: Legatura[]
  oauth_apps: OAuthAppOption[]
}) {
  const { firma, csrfToken } = usePage<SharedPageProps>().props
  const [selectedApp, setSelectedApp] = useState(
    oauth_apps[0] ? String(oauth_apps[0].id) : ""
  )

  return (
    <AppLayout>
      <Head title="Conectare ANAF · Contabilitate" />
      <PageHeader
        crumbs={[{ label: "Sistem" }, { label: "Conectare ANAF" }]}
        title="Conectare e-Factura"
        subtitle={`${firma?.denumire ?? ""} · autorizarea se face o dată pe an, în browser, cu certificatul calificat (semnătura electronică) având drept SPV pe firmă.`}
      />

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Autorizează cu certificat</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {oauth_apps.length > 0 ? (
            <>
              <form
                method="post"
                action="/anaf/authorize/"
                className="flex flex-wrap items-center gap-3"
              >
                <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken || ""} />
                <input type="hidden" name="oauth_app" value={selectedApp} />
                <Select value={selectedApp} onValueChange={setSelectedApp}>
                  <SelectTrigger className="w-[280px]" aria-label="Aplicație OAuth">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {oauth_apps.map((a) => (
                      <SelectItem key={a.id} value={String(a.id)}>
                        {a.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Button type="submit">
                  <KeyRound className="size-4" />
                  Autorizează cu certificat
                </Button>
              </form>
              <p className="text-xs text-muted-foreground">
                Browserul va cere certificatul calificat. Tokenul de acces (90 de zile) se
                reîmprospătează automat.
              </p>
            </>
          ) : (
            <Alert className="border-amber-200 bg-amber-50/70 dark:border-amber-800/60 dark:bg-amber-950/40">
              <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
              <AlertDescription>
                Nu există nicio aplicație OAuth. Adaug-o în{" "}
                <a href="/admin/efactura/anafoauthapp/add/" className="text-primary underline">
                  Administrare
                </a>{" "}
                (client_id și client_secret din portalul ANAF).
              </AlertDescription>
            </Alert>
          )}
        </CardContent>
      </Card>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="px-5">Certificat</TableHead>
                <TableHead>Token</TableHead>
                <TableHead>Acces SPV</TableHead>
                <TableHead>Refresh expiră</TableHead>
                <TableHead className="px-5 text-right">Acțiuni</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {legaturi.length > 0 ? (
                legaturi.map((l) => (
                  <TableRow key={l.id}>
                    <TableCell className="px-5 font-medium">{l.serial_certificat}</TableCell>
                    <TableCell>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StatusBadge tone={mapDjangoBadgeTone(l.badge[0])}>
                          {l.badge[1]}
                        </StatusBadge>
                        {l.avertizare && (
                          <StatusBadge tone="warn">{l.avertizare[1]}</StatusBadge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell>
                      <StatusBadge tone={mapDjangoBadgeTone(l.badge_acces[0])}>
                        {l.badge_acces[1]}
                      </StatusBadge>
                    </TableCell>
                    <TableCell>{fmtDate(l.refresh_expira_la)}</TableCell>
                    <TableCell className="px-5 text-right">
                      <div className="flex justify-end gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => router.post(`/anaf/verifica/${l.id}/`)}
                        >
                          <ShieldCheck className="size-3.5" />
                          Verifică
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => router.post(`/anaf/refresh/${l.id}/`)}
                        >
                          <RefreshCw className="size-3.5" />
                          Refresh
                        </Button>
                        <ConfirmButton
                          label="Deconectează"
                          title="Deconectezi firma de la acest token?"
                          description="Firma nu va mai putea trimite sau descărca facturi prin acest certificat până la o nouă asociere."
                          confirmLabel="Deconectează"
                          destructive
                          variant="outline"
                          size="sm"
                          onConfirm={() => router.post(`/anaf/deconecteaza/${l.id}/`)}
                        />
                      </div>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={5} className="px-5 py-8 text-center text-muted-foreground">
                    Firma nu este conectată la ANAF.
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
