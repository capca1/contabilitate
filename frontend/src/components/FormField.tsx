import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"

export function FormField({
  id,
  label,
  required,
  error,
  hint,
  className,
  children,
}: {
  id?: string
  label: string
  required?: boolean
  error?: string | string[]
  hint?: string
  className?: string
  children: React.ReactNode
}) {
  const errText = Array.isArray(error) ? error[0] : error
  return (
    <div className={cn("flex flex-col gap-1.5 min-w-0", className)}>
      <Label htmlFor={id} className="text-xs font-medium text-muted-foreground">
        {label}
        {required && <span className="text-destructive ml-0.5">*</span>}
      </Label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      {errText && <p className="text-xs text-destructive font-medium">{errText}</p>}
    </div>
  )
}
