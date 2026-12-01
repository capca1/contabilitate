import { Link } from "@inertiajs/react"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"

export interface PaginationInfo {
  page: number
  numPages: number
  hasPrevious: boolean
  hasNext: boolean
  previousPage: number | null
  nextPage: number | null
}

export function PaginationBar({
  pagination,
  buildHref,
}: {
  pagination: PaginationInfo
  buildHref: (pageNum: number) => string
}) {
  if (pagination.numPages <= 1) return null
  return (
    <div className="flex items-center gap-3">
      {pagination.hasPrevious && pagination.previousPage ? (
        <Button variant="outline" size="sm" asChild>
          <Link href={buildHref(pagination.previousPage)}>
            <ChevronLeft className="size-4" />
            Anterioare
          </Link>
        </Button>
      ) : (
        <Button variant="outline" size="sm" disabled>
          <ChevronLeft className="size-4" />
          Anterioare
        </Button>
      )}
      <span className="text-sm text-muted-foreground">
        Pagina {pagination.page} / {pagination.numPages}
      </span>
      {pagination.hasNext && pagination.nextPage ? (
        <Button variant="outline" size="sm" asChild>
          <Link href={buildHref(pagination.nextPage)}>
            Următoare
            <ChevronRight className="size-4" />
          </Link>
        </Button>
      ) : (
        <Button variant="outline" size="sm" disabled>
          Următoare
          <ChevronRight className="size-4" />
        </Button>
      )}
    </div>
  )
}
