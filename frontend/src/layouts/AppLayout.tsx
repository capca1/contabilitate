import { useEffect, useMemo, useState } from "react"
import { Link, router, usePage } from "@inertiajs/react"
import {
  Archive,
  BookOpen,
  Building2,
  Calculator,
  Check,
  ChevronRight,
  ChevronsUpDown,
  FilePlus2,
  FileText,
  FolderOpen,
  Landmark,
  LayoutDashboard,
  Link2,
  LogOut,
  Moon,
  Plus,
  Receipt,
  Repeat,
  Scale,
  Search,
  Settings,
  Sun,
  Users,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "@/components/ui/command"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Separator } from "@/components/ui/separator"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { Toaster } from "@/components/ui/sonner"
import { FlashToasts } from "@/components/FlashToasts"
import { useTheme } from "@/hooks/use-theme"
import type { SharedPageProps } from "@/types/inertia"

interface SubNavItem {
  id: string
  label: string
  href: string
  count?: number
  soon?: boolean
  live?: boolean
  external?: boolean
}

interface NavSection {
  id: string
  label: string
  icon: React.ComponentType<{ className?: string }>
  items: SubNavItem[]
}

const STORAGE_KEY = "sidebar_open_sections"
const DEFAULT_OPEN = ["vanzari", "achizitii", "trezorerie"]

function getActiveSubId(url: string): string {
  const path = url.split("?")[0]
  if (path === "/") return "panou"
  if (path === "/facturi/noua/") return "factura_noua"
  if (path.startsWith("/facturi")) return "facturi"
  if (path.startsWith("/clienti")) return "clienti"
  if (path.startsWith("/contracte")) return "contracte"
  if (path.startsWith("/anaf/documente")) return "anaf_doc"
  if (path.startsWith("/anaf/spv")) return "spv_fiscal"
  if (path.startsWith("/anaf")) return "anaf_conn"
  if (path.startsWith("/dosar/documente")) return "dosar_ext"
  if (path.startsWith("/dosar/recurente")) return "dosar_rec"
  if (path.startsWith("/dosar/arhiva")) return "dosar_arh"
  if (path.startsWith("/dosar")) return "dosar_lunar"
  if (path.startsWith("/banca/tranzactii")) return "banca_tr"
  if (path.startsWith("/banca/extrase-pdf")) return "banca_pdf"
  if (path.startsWith("/banca/importuri") || path.startsWith("/banca/import/")) return "banca_imp"
  if (path.startsWith("/banca/reguli")) return "banca_reg"
  if (path.startsWith("/banca")) return "banca_acasa"
  if (path.startsWith("/persoane")) return "persoane"
  if (path.startsWith("/contabilitate/plan")) return "plan_conturi"
  if (path.startsWith("/contabilitate/solduri-initiale")) return "solduri_init"
  if (path.startsWith("/contabilitate/note")) return "note_contabile"
  if (path.startsWith("/contabilitate/inchidere")) return "inchidere_luna"
  if (path.startsWith("/contabilitate/balanta") || path.startsWith("/contabilitate/fisa")) return "balanta"
  return ""
}

const SUB_TITLES: Record<string, string> = {
  panou: "Panou",
  facturi: "Facturi emise",
  factura_noua: "Factură nouă",
  clienti: "Clienți",
  contracte: "Contracte",
  anaf_doc: "Documente ANAF",
  spv_fiscal: "Mesaje & Fișe SPV",
  anaf_conn: "Conectare ANAF",
  dosar_ext: "Documente externe",
  dosar_rec: "Documente recurente",
  dosar_arh: "Arhivă dosare",
  dosar_lunar: "Dosar contabil",
  banca_tr: "Tranzacții bancare",
  banca_pdf: "Extrase PDF",
  banca_imp: "Istoric importuri",
  banca_reg: "Reguli clasificare",
  banca_acasa: "Conturi & Import extrase",
  persoane: "Decontări persoane",
  plan_conturi: "Plan de conturi",
  solduri_init: "Solduri inițiale",
  note_contabile: "Note contabile",
  inchidere_luna: "Închidere de lună",
  balanta: "Balanță de verificare",
}

function loadOpenSections(): Record<string, boolean> {
  const initial: Record<string, boolean> = {}
  for (const id of DEFAULT_OPEN) initial[id] = true
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (parsed && typeof parsed === "object") {
        return { ...initial, ...parsed }
      }
    }
  } catch {
    // ignore storage errors
  }
  return initial
}

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { url, props } = usePage<SharedPageProps>()
  const { auth, firma, firmePermise, navCounts } = props
  const { theme, toggleTheme } = useTheme()
  const [cmdOpen, setCmdOpen] = useState(false)
  const [openSections, setOpenSections] = useState<Record<string, boolean>>(loadOpenSections)

  const activeSubId = getActiveSubId(url)

  const sections: NavSection[] = useMemo(
    () => [
      {
        id: "vanzari",
        label: "Vânzări",
        icon: Receipt,
        items: [
          {
            id: "facturi",
            label: "Facturi emise",
            href: "/facturi/",
            count: navCounts?.de_trimis || undefined,
          },
          { id: "factura_noua", label: "Factură nouă", href: "/facturi/noua/" },
          { id: "clienti", label: "Clienți", href: "/clienti/" },
          {
            id: "contracte",
            label: "Contracte",
            href: "/contracte/",
            count: navCounts?.contracte || undefined,
          },
        ],
      },
      {
        id: "achizitii",
        label: "Documente & Dosar",
        icon: FolderOpen,
        items: [
          {
            id: "anaf_doc",
            label: "Documente ANAF",
            href: "/anaf/documente/",
            count: navCounts?.noi || undefined,
          },
          { id: "spv_fiscal", label: "Mesaje & Fișe SPV", href: "/anaf/spv/" },
          {
            id: "dosar_ext",
            label: "Documente externe",
            href: "/dosar/documente/",
            count: navCounts?.fara_plata || undefined,
          },
          { id: "dosar_lunar", label: "Dosar contabil", href: "/dosar/" },
          { id: "dosar_rec", label: "Documente recurente", href: "/dosar/recurente/" },
          { id: "dosar_arh", label: "Arhivă dosare", href: "/dosar/arhiva/" },
        ],
      },
      {
        id: "trezorerie",
        label: "Trezorerie",
        icon: Landmark,
        items: [
          {
            id: "banca_acasa",
            label: "Conturi & Import",
            href: "/banca/",
            count: navCounts?.nepotrivite || undefined,
          },
          { id: "banca_tr", label: "Tranzacții bancare", href: "/banca/tranzactii/" },
          { id: "banca_pdf", label: "Extrase PDF", href: "/banca/extrase-pdf/" },
          { id: "banca_imp", label: "Istoric importuri", href: "/banca/importuri/" },
          { id: "banca_reg", label: "Reguli clasificare", href: "/banca/reguli/" },
          { id: "persoane", label: "Decontări persoane", href: "/persoane/" },
          { id: "plati", label: "Plăți și scadențe", href: "#", soon: true },
        ],
      },
      {
        id: "contabilitate",
        label: "Contabilitate",
        icon: BookOpen,
        items: [
          { id: "plan_conturi", label: "Plan de conturi", href: "/contabilitate/plan/" },
          { id: "solduri_init", label: "Solduri inițiale", href: "/contabilitate/solduri-initiale/" },
          { id: "note_contabile", label: "Note contabile", href: "/contabilitate/note/" },
          { id: "inchidere_luna", label: "Închidere de lună", href: "/contabilitate/inchidere/" },
          { id: "balanta", label: "Balanță de verificare", href: "/contabilitate/balanta/" },
        ],
      },
      {
        id: "fiscalitate",
        label: "Fiscalitate",
        icon: Calculator,
        items: [
          { id: "tva_decont", label: "TVA & Decont D300", href: "#", soon: true },
          { id: "impozit", label: "Impozit micro / profit", href: "#", soon: true },
          { id: "dividende", label: "Dividende & Salarii", href: "#", soon: true },
        ],
      },
      {
        id: "sistem",
        label: "Sistem",
        icon: Settings,
        items: [
          { id: "anaf_conn", label: "Conectare ANAF", href: "/anaf/", live: true },
          ...(auth.user?.isStaff
            ? [{ id: "admin", label: "Administrare", href: "/admin/", external: true }]
            : []),
        ],
      },
    ],
    [auth.user?.isStaff, navCounts]
  )

  const activeSectionId = useMemo(() => {
    for (const s of sections) {
      if (s.items.some((i) => i.id === activeSubId)) return s.id
    }
    return ""
  }, [sections, activeSubId])

  useEffect(() => {
    if (!activeSectionId) return
    setOpenSections((prev) => {
      if (prev[activeSectionId]) return prev
      const next = { ...prev, [activeSectionId]: true }
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      } catch {
        // ignore
      }
      return next
    })
  }, [activeSectionId])

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        setCmdOpen((open) => !open)
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [])

  function toggleSection(id: string, open: boolean) {
    setOpenSections((prev) => {
      const next = { ...prev, [id]: open }
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      } catch {
        // ignore
      }
      return next
    })
  }

  function switchFirma(newId: string) {
    router.post(`/firme/comuta/${newId}/`, { next: url })
  }

  function handleLogout() {
    router.post("/logout/")
  }

  function go(href: string) {
    setCmdOpen(false)
    router.visit(href)
  }

  return (
    <SidebarProvider>
      <Sidebar variant="inset" collapsible="icon">
        <SidebarHeader>
          <SidebarMenu>
            <SidebarMenuItem>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <SidebarMenuButton
                    size="lg"
                    className="data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground"
                  >
                    <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground font-semibold">
                      C
                    </div>
                    <div className="grid flex-1 text-left text-sm leading-tight">
                      <span className="truncate font-semibold">
                        {firma ? firma.denumire : "Contabilitate"}
                      </span>
                      <span className="truncate text-xs text-muted-foreground">
                        {firma
                          ? `CUI ${firma.cif}${firma.mediu_anaf === "test" ? " · test" : ""}`
                          : "Selectează firma"}
                      </span>
                    </div>
                    <ChevronsUpDown className="ml-auto size-4 opacity-60" />
                  </SidebarMenuButton>
                </DropdownMenuTrigger>
                <DropdownMenuContent
                  className="w-[--radix-dropdown-menu-trigger-width] min-w-56 rounded-lg"
                  align="start"
                  side="bottom"
                  sideOffset={4}
                >
                  <DropdownMenuLabel className="text-xs text-muted-foreground">
                    Firme disponibile
                  </DropdownMenuLabel>
                  {firmePermise.map((f) => (
                    <DropdownMenuItem
                      key={f.id}
                      onClick={() => switchFirma(String(f.id))}
                      className="gap-2 p-2 cursor-pointer"
                    >
                      <div className="flex size-6 items-center justify-center rounded-sm border bg-background">
                        <Building2 className="size-3.5" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="truncate text-sm font-medium">{f.denumire}</div>
                        <div className="text-xs text-muted-foreground">{f.cif_tva}</div>
                      </div>
                      {firma?.id === f.id && <Check className="size-4 text-primary" />}
                    </DropdownMenuItem>
                  ))}
                  {auth.user?.isStaff && (
                    <>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem asChild>
                        <a href="/admin/firme/firma/" className="gap-2 p-2 cursor-pointer">
                          <Settings className="size-4 text-muted-foreground" />
                          <span>Gestionează firmele</span>
                        </a>
                      </DropdownMenuItem>
                    </>
                  )}
                </DropdownMenuContent>
              </DropdownMenu>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarHeader>

        <SidebarContent>
          <SidebarGroup className="pb-0">
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  asChild
                  isActive={activeSubId === "panou"}
                  tooltip="Panou"
                  className="data-[active=true]:bg-primary/10 data-[active=true]:text-primary data-[active=true]:font-semibold"
                >
                  <Link
                    href="/"
                    aria-current={activeSubId === "panou" ? "page" : undefined}
                  >
                    <LayoutDashboard className="size-4" />
                    <span>Panou</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarGroup>

          <SidebarGroup>
            <SidebarGroupLabel>Module</SidebarGroupLabel>
            <SidebarMenu>
              {sections.map((section) => {
                const Icon = section.icon
                const isOpen = !!openSections[section.id]
                const isSectionActive = section.id === activeSectionId
                const sectionCount = section.items.reduce(
                  (sum, it) => sum + (it.count ?? 0),
                  0
                )

                return (
                  <Collapsible
                    key={section.id}
                    asChild
                    open={isOpen}
                    onOpenChange={(open) => toggleSection(section.id, open)}
                    className="group/collapsible"
                  >
                    <SidebarMenuItem>
                      <CollapsibleTrigger asChild>
                        <SidebarMenuButton
                          tooltip={section.label}
                          className={
                            isSectionActive
                              ? "font-semibold text-foreground"
                              : undefined
                          }
                        >
                          <Icon className="size-4" />
                          <span>{section.label}</span>
                          {!isOpen && sectionCount > 0 && (
                            <span className="ml-auto mr-1 rounded-full bg-primary/15 px-1.5 py-0.2 text-[11px] font-medium text-primary">
                              {sectionCount}
                            </span>
                          )}
                          <ChevronRight
                            className={`size-4 shrink-0 text-muted-foreground transition-transform duration-200 group-data-[state=open]/collapsible:rotate-90 ${
                              !isOpen && sectionCount > 0 ? "" : "ml-auto"
                            }`}
                          />
                        </SidebarMenuButton>
                      </CollapsibleTrigger>
                      <CollapsibleContent>
                        <SidebarMenuSub>
                          {section.items.map((item) => {
                            const active = item.id === activeSubId
                            if (item.soon) {
                              return (
                                <SidebarMenuSubItem key={item.id}>
                                  <SidebarMenuSubButton
                                    aria-disabled="true"
                                    className="opacity-55 cursor-not-allowed pointer-events-none justify-between"
                                  >
                                    <span className="truncate">{item.label}</span>
                                    <span className="text-[10px] text-muted-foreground shrink-0">
                                      curând
                                    </span>
                                  </SidebarMenuSubButton>
                                </SidebarMenuSubItem>
                              )
                            }
                            if (item.external) {
                              return (
                                <SidebarMenuSubItem key={item.id}>
                                  <SidebarMenuSubButton asChild>
                                    <a href={item.href}>
                                      <span>{item.label}</span>
                                    </a>
                                  </SidebarMenuSubButton>
                                </SidebarMenuSubItem>
                              )
                            }
                            return (
                              <SidebarMenuSubItem key={item.id}>
                                <SidebarMenuSubButton
                                  asChild
                                  isActive={active}
                                  className="justify-between data-[active=true]:bg-primary/10 data-[active=true]:text-primary data-[active=true]:font-medium"
                                >
                                  <Link
                                    href={item.href}
                                    aria-current={active ? "page" : undefined}
                                  >
                                    <span className="truncate">{item.label}</span>
                                    {item.count ? (
                                      <SidebarMenuBadge className="static bg-primary text-primary-foreground rounded-full px-1.5 h-4 min-w-4 text-[10px]">
                                        {item.count}
                                      </SidebarMenuBadge>
                                    ) : item.live ? (
                                      <span
                                        className="size-2 rounded-full bg-emerald-500 shrink-0"
                                        title="Conexiune ANAF"
                                      />
                                    ) : null}
                                  </Link>
                                </SidebarMenuSubButton>
                              </SidebarMenuSubItem>
                            )
                          })}
                        </SidebarMenuSub>
                      </CollapsibleContent>
                    </SidebarMenuItem>
                  </Collapsible>
                )
              })}
            </SidebarMenu>
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter>
          {auth.user && (
            <SidebarMenu>
              <SidebarMenuItem>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <SidebarMenuButton
                      size="lg"
                      className="data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground"
                    >
                      <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary text-xs font-semibold">
                        {auth.user.username.slice(0, 2).toUpperCase()}
                      </div>
                      <div className="grid flex-1 text-left text-sm leading-tight">
                        <span className="truncate font-semibold">{auth.user.fullName}</span>
                        <span className="truncate text-xs text-muted-foreground">
                          {auth.user.isSuperuser ? "Administrator" : "Utilizator"}
                        </span>
                      </div>
                      <ChevronsUpDown className="ml-auto size-4 opacity-60" />
                    </SidebarMenuButton>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent
                    className="w-[--radix-dropdown-menu-trigger-width] min-w-52 rounded-lg"
                    side="top"
                    align="end"
                    sideOffset={4}
                  >
                    <DropdownMenuLabel className="font-normal">
                      <div className="flex flex-col space-y-0.5">
                        <p className="text-sm font-medium leading-none">{auth.user.fullName}</p>
                        <p className="text-xs text-muted-foreground">@{auth.user.username}</p>
                      </div>
                    </DropdownMenuLabel>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onClick={toggleTheme} className="gap-2 cursor-pointer">
                      {theme === "dark" ? (
                        <Sun className="size-4" />
                      ) : (
                        <Moon className="size-4" />
                      )}
                      <span>{theme === "dark" ? "Mod luminos" : "Mod întunecat"}</span>
                    </DropdownMenuItem>
                    {auth.user.isStaff && (
                      <DropdownMenuItem asChild>
                        <a href="/admin/" className="gap-2 cursor-pointer">
                          <Settings className="size-4" />
                          <span>Administrare</span>
                        </a>
                      </DropdownMenuItem>
                    )}
                    <DropdownMenuSeparator />
                    <DropdownMenuItem
                      onClick={handleLogout}
                      className="gap-2 text-destructive focus:text-destructive cursor-pointer"
                    >
                      <LogOut className="size-4" />
                      <span>Ieșire</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </SidebarMenuItem>
            </SidebarMenu>
          )}
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>

      <SidebarInset className="shadow-xs border border-border/60 overflow-hidden">
        <header
          data-print-hide
          className="flex h-14 shrink-0 items-center justify-between gap-2 border-b px-4 sm:px-6"
        >
          <div className="flex items-center gap-2 min-w-0">
            <SidebarTrigger className="-ml-1" />
            <Separator orientation="vertical" className="mr-1 h-4" />
            <span className="text-sm font-medium truncate">
              {SUB_TITLES[activeSubId] ?? "Contabilitate"}
            </span>
            {firma?.mediu_anaf === "test" && (
              <Badge variant="secondary" className="text-[11px] font-normal hidden sm:inline-flex">
                Mediu test
              </Badge>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setCmdOpen(true)}
              className="h-8 gap-2 text-muted-foreground font-normal px-2.5 sm:w-56 sm:justify-between"
            >
              <span className="inline-flex items-center gap-1.5">
                <Search className="size-3.5" />
                <span className="hidden sm:inline">Caută rapid…</span>
              </span>
              <kbd className="pointer-events-none hidden sm:inline-flex h-5 select-none items-center gap-1 rounded border bg-muted px-1.5 font-mono text-[10px] font-medium text-muted-foreground">
                Ctrl K
              </kbd>
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              title={theme === "dark" ? "Comută pe modul luminos" : "Comută pe modul întunecat"}
              aria-label="Schimbă tema"
              className="size-8"
            >
              {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-6 sm:px-8 sm:pb-14 space-y-6">
          {children}
        </main>
      </SidebarInset>

      <CommandDialog open={cmdOpen} onOpenChange={setCmdOpen}>
        <CommandInput placeholder="Mergi la un modul sau o acțiune…" />
        <CommandList>
          <CommandEmpty>Niciun rezultat.</CommandEmpty>
          <CommandGroup heading="Acțiuni rapide">
            <CommandItem onSelect={() => go("/facturi/noua/")}>
              <Plus className="size-4" />
              <span>Factură nouă</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/clienti/nou/")}>
              <Plus className="size-4" />
              <span>Client nou (ANAF / VIES)</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contracte/nou/")}>
              <Plus className="size-4" />
              <span>Contract nou</span>
            </CommandItem>
            <CommandItem
              onSelect={() => {
                toggleTheme()
                setCmdOpen(false)
              }}
            >
              {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
              <span>Comută tema Light / Dark</span>
            </CommandItem>
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Vânzări & Documente">
            <CommandItem onSelect={() => go("/")}>
              <LayoutDashboard className="size-4" />
              <span>Panou</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/facturi/")}>
              <FileText className="size-4" />
              <span>Facturi emise</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/clienti/")}>
              <Building2 className="size-4" />
              <span>Clienți</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contracte/")}>
              <FileText className="size-4" />
              <span>Contracte</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/anaf/documente/")}>
              <FileText className="size-4" />
              <span>Documente ANAF</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/anaf/spv/")}>
              <FileText className="size-4" />
              <span>Mesaje & Fișe SPV</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/documente/")}>
              <FilePlus2 className="size-4" />
              <span>Documente externe</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/")}>
              <FolderOpen className="size-4" />
              <span>Dosar contabil</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/recurente/")}>
              <Repeat className="size-4" />
              <span>Documente recurente</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/arhiva/")}>
              <Archive className="size-4" />
              <span>Arhivă dosare</span>
            </CommandItem>
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Trezorerie & Sistem">
            <CommandItem onSelect={() => go("/banca/")}>
              <Landmark className="size-4" />
              <span>Conturi & Import extrase</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/tranzactii/")}>
              <Scale className="size-4" />
              <span>Tranzacții bancare</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/extrase-pdf/")}>
              <FileText className="size-4" />
              <span>Extrase PDF</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/importuri/")}>
              <Archive className="size-4" />
              <span>Istoric importuri</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/reguli/")}>
              <Settings className="size-4" />
              <span>Reguli clasificare</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/persoane/")}>
              <Users className="size-4" />
              <span>Decontări persoane</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/anaf/")}>
              <Link2 className="size-4" />
              <span>Conectare ANAF</span>
            </CommandItem>
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Contabilitate">
            <CommandItem onSelect={() => go("/contabilitate/plan/")}>
              <BookOpen className="size-4" />
              <span>Plan de conturi</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contabilitate/solduri-initiale/")}>
              <Scale className="size-4" />
              <span>Solduri inițiale</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contabilitate/note/")}>
              <FileText className="size-4" />
              <span>Note contabile</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contabilitate/inchidere/")}>
              <Calculator className="size-4" />
              <span>Închidere de lună</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/contabilitate/balanta/")}>
              <Scale className="size-4" />
              <span>Balanță de verificare</span>
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </CommandDialog>

      <FlashToasts />
      <Toaster richColors position="top-right" />
    </SidebarProvider>
  )
}
