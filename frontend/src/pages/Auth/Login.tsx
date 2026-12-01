import { Head, useForm } from "@inertiajs/react"
import { AlertCircle } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { FormField } from "@/components/FormField"
import { BareLayout } from "@/layouts/BareLayout"

interface Props {
  next?: string
  errors?: Record<string, string>
}

export default function Login({ next = "", errors: serverErrors }: Props) {
  const { data, setData, post, processing, errors } = useForm({
    username: "",
    password: "",
    next,
  })

  const allErrors: Record<string, string | undefined> = { ...serverErrors, ...errors }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    post("/login/")
  }

  return (
    <BareLayout>
      <Head title="Autentificare · Contabilitate" />
      <div className="flex items-center justify-center gap-2.5 pb-1">
        <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-sm font-semibold text-primary-foreground">
          C
        </span>
        <span className="text-lg font-semibold tracking-tight">Contabilitate</span>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Autentificare</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {allErrors.__all__ && (
              <Alert variant="destructive">
                <AlertCircle className="size-4" />
                <AlertDescription>{allErrors.__all__}</AlertDescription>
              </Alert>
            )}

            <FormField
              id="username"
              label="Utilizator"
              required
              error={allErrors.username}
            >
              <Input
                id="username"
                name="username"
                autoComplete="username"
                autoFocus
                value={data.username}
                onChange={(e) => setData("username", e.target.value)}
                required
              />
            </FormField>

            <FormField
              id="password"
              label="Parolă"
              required
              error={allErrors.password}
            >
              <Input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={data.password}
                onChange={(e) => setData("password", e.target.value)}
                required
              />
            </FormField>

            <Button type="submit" className="w-full" disabled={processing}>
              {processing ? "Se autentifică…" : "Intră"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </BareLayout>
  )
}
