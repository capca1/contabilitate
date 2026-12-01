import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

export type StatusTone = "ok" | "warn" | "bad" | "info" | "mute"

const TONE_CLASSES: Record<StatusTone, string> = {
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/60 dark:text-emerald-300",
  warn: "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/60 dark:text-amber-300",
  bad: "border-red-200 bg-red-50 text-red-800 dark:border-red-800/60 dark:bg-red-950/60 dark:text-red-300",
  info: "border-blue-200 bg-blue-50 text-blue-800 dark:border-blue-800/60 dark:bg-blue-950/60 dark:text-blue-300",
  mute: "border-border bg-muted text-muted-foreground",
}

const DOT_CLASSES: Record<StatusTone, string> = {
  ok: "bg-emerald-600 dark:bg-emerald-400",
  warn: "bg-amber-600 dark:bg-amber-400",
  bad: "bg-red-600 dark:bg-red-400",
  info: "bg-blue-600 dark:bg-blue-400",
  mute: "bg-muted-foreground",
}

export function StatusBadge({
  tone = "mute",
  children,
  dot = true,
  className,
}: {
  tone?: StatusTone
  children: React.ReactNode
  dot?: boolean
  className?: string
}) {
  return (
    <Badge
      variant="outline"
      className={cn("gap-1.5 rounded-full font-medium whitespace-nowrap", TONE_CLASSES[tone], className)}
    >
      {dot && <span className={cn("size-1.5 rounded-full shrink-0", DOT_CLASSES[tone])} />}
      {children}
    </Badge>
  )
}

export function AnafChip({
  emisa,
  stare_anaf,
}: {
  emisa: boolean
  stare_anaf: string
}) {
  if (!emisa) return <StatusBadge tone="mute">Ciornă</StatusBadge>
  switch (stare_anaf) {
    case "ok":
      return <StatusBadge tone="ok">Validată ANAF</StatusBadge>
    case "in_prelucrare":
      return <StatusBadge tone="info">În prelucrare</StatusBadge>
    case "nok":
      return <StatusBadge tone="bad">Respinsă ANAF</StatusBadge>
    case "eroare":
      return <StatusBadge tone="bad">Eroare transmitere</StatusBadge>
    default:
      return <StatusBadge tone="warn">De trimis la ANAF</StatusBadge>
  }
}

export function mapDjangoBadgeTone(level: string): StatusTone {
  if (level === "success" || level === "ok") return "ok"
  if (level === "danger" || level === "error" || level === "bad") return "bad"
  if (level === "warning" || level === "warn") return "warn"
  if (level === "info") return "info"
  return "mute"
}
