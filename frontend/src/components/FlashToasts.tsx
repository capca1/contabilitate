import { useEffect, useRef } from "react"
import { usePage } from "@inertiajs/react"
import { toast } from "sonner"
import type { FlashMessage, SharedPageProps } from "@/types/inertia"

export function FlashToasts() {
  const page = usePage<SharedPageProps>()
  const flashObj = page.flash as { messages?: FlashMessage[] } | undefined
  const messages = Array.isArray(flashObj?.messages) ? flashObj.messages : undefined
  const lastRef = useRef<FlashMessage[] | undefined>(undefined)

  useEffect(() => {
    if (!messages || messages.length === 0 || messages === lastRef.current) return
    lastRef.current = messages
    for (const m of messages) {
      if (m.level === "error") {
        toast.error(m.message)
      } else if (m.level === "warning") {
        toast.warning(m.message)
      } else if (m.level === "success") {
        toast.success(m.message)
      } else {
        toast.info(m.message)
      }
    }
  }, [messages])

  return null
}
