const numFmt = new Intl.NumberFormat("ro-RO", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function parseNumber(val: string | number | null | undefined): number {
  if (typeof val === "number") return Number.isFinite(val) ? val : 0
  if (!val) return 0
  const cleaned = String(val).trim().replace(/\s/g, "").replace(",", ".")
  const n = Number.parseFloat(cleaned)
  return Number.isFinite(n) ? n : 0
}

export function fmtMoney(val: string | number | null | undefined, currency?: string): string {
  if (val === null || val === undefined || val === "") return "—"
  const formatted = numFmt.format(parseNumber(val))
  return currency ? `${formatted} ${currency}` : formatted
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—"
  const datePart = iso.slice(0, 10)
  const parts = datePart.split("-")
  if (parts.length !== 3) return iso
  return `${parts[2]}.${parts[1]}.${parts[0]}`
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—"
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, "0")
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function fmtFileSize(bytes: number): string {
  if (!bytes) return "0 B"
  const units = ["B", "KB", "MB", "GB"]
  let i = 0
  let v = bytes
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i++
  }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}

/**
 * Reduce pozele înainte de încărcare: latura maximă 2400 px, JPEG 82%.
 * Fișierele non-imagine (PDF/XML) și pozele deja mici rămân neschimbate.
 */
export async function compressImageIfNeeded(file: File): Promise<File> {
  const MAX = 2400
  const QUALITY = 0.82
  const THRESHOLD = 700 * 1024
  if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size < THRESHOLD) {
    return file
  }
  return new Promise((resolve) => {
    const img = new Image()
    const url = URL.createObjectURL(file)
    img.onload = () => {
      URL.revokeObjectURL(url)
      const s = Math.min(1, MAX / Math.max(img.width, img.height))
      if (s >= 1 && file.size < 2 * 1024 * 1024) {
        resolve(file)
        return
      }
      const canvas = document.createElement("canvas")
      canvas.width = Math.round(img.width * s)
      canvas.height = Math.round(img.height * s)
      const ctx = canvas.getContext("2d")
      if (!ctx) {
        resolve(file)
        return
      }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
      canvas.toBlob(
        (blob) => {
          if (blob && blob.size < file.size) {
            resolve(
              new File([blob], file.name.replace(/\.\w+$/, ".jpg"), {
                type: "image/jpeg",
              })
            )
          } else {
            resolve(file)
          }
        },
        "image/jpeg",
        QUALITY
      )
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      resolve(file)
    }
    img.src = url
  })
}
