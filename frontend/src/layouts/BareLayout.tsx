import { Moon, Sun } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Toaster } from "@/components/ui/sonner"
import { FlashToasts } from "@/components/FlashToasts"
import { useTheme } from "@/hooks/use-theme"

export function BareLayout({ children }: { children: React.ReactNode }) {
  const { theme, toggleTheme } = useTheme()

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-background p-6">
      <div className="fixed right-4 top-4">
        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={toggleTheme}
          title={theme === "dark" ? "Mod luminos" : "Mod întunecat"}
          aria-label="Schimbă tema"
        >
          {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
        </Button>
      </div>
      <div className="w-full max-w-[440px] space-y-4">{children}</div>
      <FlashToasts />
      <Toaster richColors position="top-right" />
    </div>
  )
}
