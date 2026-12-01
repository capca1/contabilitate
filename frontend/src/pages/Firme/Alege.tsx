import { Head, router, usePage } from "@inertiajs/react"
import { Building2, LogOut } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { BareLayout } from "@/layouts/BareLayout"
import type { SharedPageProps } from "@/types/inertia"

export default function Alege() {
  const { firmePermise } = usePage<SharedPageProps>().props

  return (
    <BareLayout>
      <Head title="Alege firma · Contabilitate" />
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Firme</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {firmePermise.length > 0 ? (
            <div className="space-y-2">
              {firmePermise.map((f) => (
                <Button
                  key={f.id}
                  type="button"
                  variant="outline"
                  className="w-full justify-start gap-2.5 h-auto py-2.5"
                  onClick={() => router.post(`/firme/comuta/${f.id}/`)}
                >
                  <Building2 className="size-4 text-muted-foreground shrink-0" />
                  <span className="truncate font-medium">{f.denumire}</span>
                  <span className="ml-auto text-xs text-muted-foreground shrink-0">
                    {f.cif_tva}
                  </span>
                </Button>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              Nu ai acces la nicio firmă. Un administrator trebuie să creeze firma și accesul în{" "}
              <a href="/admin/" className="text-primary underline">
                Administrare
              </a>
              .
            </p>
          )}
          <Button
            type="button"
            variant="ghost"
            className="w-full"
            onClick={() => router.post("/logout/")}
          >
            <LogOut className="size-4" />
            Ieșire
          </Button>
        </CardContent>
      </Card>
    </BareLayout>
  )
}
