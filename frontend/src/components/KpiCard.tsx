import { Link } from "@inertiajs/react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"

export function KpiCard({
  label,
  value,
  unit,
  description,
  href,
  tone = "default",
  active = false,
  icon: Icon,
}: {
  label: string
  value: React.ReactNode
  unit?: string
  description?: React.ReactNode
  href?: string
  tone?: "default" | "ok" | "warn" | "bad" | "accent"
  active?: boolean
  icon?: React.ComponentType<{ className?: string }>
}) {
  const valueClass = {
    default: "text-foreground",
    ok: "text-emerald-600 dark:text-emerald-400",
    warn: "text-amber-600 dark:text-amber-400",
    bad: "text-destructive",
    accent: "text-primary",
  }[tone]

  const content = (
    <Card
      className={cn(
        "gap-2 py-4 shadow-xs transition-all",
        href && "hover:border-primary/40 hover:shadow-sm cursor-pointer",
        active && "border-primary ring-1 ring-primary"
      )}
    >
      <CardHeader className="flex-row items-center justify-between space-y-0 px-5 pb-0 pt-0">
        <CardTitle className="text-xs font-medium text-muted-foreground">{label}</CardTitle>
        {Icon && <Icon className="size-4 text-muted-foreground/70" />}
      </CardHeader>
      <CardContent className="px-5 pt-0 flex flex-col gap-1">
        <div className={cn("text-2xl font-bold tracking-tight leading-none", valueClass)}>
          {value}
          {unit && <span className="ml-1 text-sm font-medium text-muted-foreground">{unit}</span>}
        </div>
        {description && <p className="text-xs text-muted-foreground">{description}</p>}
      </CardContent>
    </Card>
  )

  if (href) {
    return (
      <Link href={href} className="block focus-visible:outline-none">
        {content}
      </Link>
    )
  }
  return content
}
