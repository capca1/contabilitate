import { useEffect, useState } from "react"
import { Link, router, usePage } from "@inertiajs/react"
import {
  Archive,
  Building2,
  Check,
  ChevronsUpDown,
  Download,
  FileCheck,
  FilePlus2,
  FileText,
  FolderOpen,
  Landmark,
  LayoutDashboard,
  Link2,
  LogOut,
  Moon,
  Plus,
  Search,
  Settings,
  Sun,
  Users,
  Wallet,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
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
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { Toaster } from "@/components/ui/sonner"
import { FlashToasts } from "@/components/FlashToasts"
import { useTheme } from "@/hooks/use-theme"
import type { SharedPageProps } from "@/types/inertia"

interface NavItem {
  id: string
  label: string
  href: string
  icon: React.ComponentType<{ className?: string }>
  count?: number
  soon?: boolean
  live?: boolean
  external?: boolean
  active: boolean
}

function getActiveId(url: string): string {
  const path = url.split("?")[0]
  if (path === "/") return "panou"
  if (path.startsWith("/facturi")) return "facturi"
  if (path.startsWith("/clienti")) return "clienti"
  if (path.startsWith("/anaf/documente")) return "primite"
  if (path.startsWith("/anaf")) return "anaf"
  if (path.startsWith("/dosar/documente")) return "externe"
  if (path.startsWith("/dosar/arhiva")) return "arhiva"
  if (path.startsWith("/dosar")) return "dosar"
  if (path.startsWith("/banca")) return "extrase"
  if (path.startsWith("/persoane")) return "persoane"
  return ""
}

const SECTION_TITLES: Record<string, string> = {
  panou: "Panou",
  facturi: "Facturi emise",
  clienti: "Clienți",
  primite: "Documente ANAF",
  externe: "Documente externe",
  dosar: "Dosar contabil",
  arhiva: "Arhivă dosare",
  extrase: "Extrase bancare",
  persoane: "Decontări persoane",
  anaf: "Conectare ANAF",
}

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { url, props } = usePage<SharedPageProps>()
  const { auth, firma, firmePermise, navCounts } = props
  const { theme, toggleTheme } = useTheme()
  const [cmdOpen, setCmdOpen] = useState(false)
  const activeId = getActiveId(url)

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

  const groups: { name: string; items: NavItem[] }[] = [
    {
      name: "Prezentare",
      items: [
        {
          id: "panou",
          label: "Panou",
          href: "/",
          icon: LayoutDashboard,
          active: activeId === "panou",
        },
      ],
    },
    {
      name: "Facturare",
      items: [
        {
          id: "facturi",
          label: "Facturi emise",
          href: "/facturi/",
          icon: FileText,
          count: navCounts?.de_trimis || undefined,
          active: activeId === "facturi",
        },
        {
          id: "clienti",
          label: "Clienți",
          href: "/clienti/",
          icon: Building2,
          active: activeId === "clienti",
        },
      ],
    },
    {
      name: "Documente",
      items: [
        {
          id: "primite",
          label: "Documente ANAF",
          href: "/anaf/documente/",
          icon: Download,
          count: navCounts?.noi || undefined,
          active: activeId === "primite",
        },
        {
          id: "externe",
          label: "Documente externe",
          href: "/dosar/documente/",
          icon: FilePlus2,
          count: navCounts?.fara_plata || undefined,
          active: activeId === "externe",
        },
        {
          id: "dosar",
          label: "Dosar contabil",
          href: "/dosar/",
          icon: FolderOpen,
          active: activeId === "dosar",
        },
        {
          id: "contracte",
          label: "Contracte",
          href: "#",
          icon: FileCheck,
          soon: true,
          active: false,
        },
        {
          id: "arhiva",
          label: "Arhivă",
          href: "/dosar/arhiva/",
          icon: Archive,
          active: activeId === "arhiva",
        },
      ],
    },
    {
      name: "Bani",
      items: [
        {
          id: "extrase",
          label: "Extrase bancare",
          href: "/banca/",
          icon: Landmark,
          count: navCounts?.nepotrivite || undefined,
          active: activeId === "extrase",
        },
        {
          id: "persoane",
          label: "Decontări persoane",
          href: "/persoane/",
          icon: Users,
          active: activeId === "persoane",
        },
        {
          id: "plati",
          label: "Plăți și scadențe",
          href: "#",
          icon: Wallet,
          soon: true,
          active: false,
        },
      ],
    },
    {
      name: "Sistem",
      items: [
        {
          id: "anaf",
          label: "Conectare ANAF",
          href: "/anaf/",
          icon: Link2,
          live: true,
          active: activeId === "anaf",
        },
        ...(auth.user?.isStaff
          ? [
              {
                id: "setari",
                label: "Administrare",
                href: "/admin/",
                icon: Settings,
                external: true,
                active: false,
              },
            ]
          : []),
      ],
    },
  ]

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
          {groups.map((g) => (
            <SidebarGroup key={g.name}>
              <SidebarGroupLabel>{g.name}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {g.items.map((item) => {
                    const Icon = item.icon
                    if (item.soon) {
                      return (
                        <SidebarMenuItem key={item.id}>
                          <SidebarMenuButton
                            disabled
                            tooltip={`${item.label} (în curând)`}
                            className="opacity-60 cursor-not-allowed"
                          >
                            <Icon className="size-4" />
                            <span>{item.label}</span>
                          </SidebarMenuButton>
                          <SidebarMenuBadge className="text-[10px] text-muted-foreground font-normal">
                            în curând
                          </SidebarMenuBadge>
                        </SidebarMenuItem>
                      )
                    }
                    if (item.external) {
                      return (
                        <SidebarMenuItem key={item.id}>
                          <SidebarMenuButton asChild tooltip={item.label}>
                            <a href={item.href}>
                              <Icon className="size-4" />
                              <span>{item.label}</span>
                            </a>
                          </SidebarMenuButton>
                        </SidebarMenuItem>
                      )
                    }
                    return (
                      <SidebarMenuItem key={item.id}>
                        <SidebarMenuButton
                          asChild
                          isActive={item.active}
                          tooltip={item.label}
                          className="data-[active=true]:bg-primary/10 data-[active=true]:text-primary data-[active=true]:font-semibold"
                        >
                          <Link
                            href={item.href}
                            aria-current={item.active ? "page" : undefined}
                          >
                            <Icon className="size-4" />
                            <span>{item.label}</span>
                          </Link>
                        </SidebarMenuButton>
                        {item.count ? (
                          <SidebarMenuBadge className="bg-primary text-primary-foreground rounded-full px-1.5 text-[11px]">
                            {item.count}
                          </SidebarMenuBadge>
                        ) : item.live ? (
                          <SidebarMenuBadge>
                            <span
                              className="size-2 rounded-full bg-emerald-500"
                              title="Conexiune ANAF"
                            />
                          </SidebarMenuBadge>
                        ) : null}
                      </SidebarMenuItem>
                    )
                  })}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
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
              {SECTION_TITLES[activeId] ?? "Contabilitate"}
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
          <CommandGroup heading="Navigare">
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
            <CommandItem onSelect={() => go("/anaf/documente/")}>
              <Download className="size-4" />
              <span>Documente ANAF</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/documente/")}>
              <FilePlus2 className="size-4" />
              <span>Documente externe</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/dosar/")}>
              <FolderOpen className="size-4" />
              <span>Dosar contabil</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/")}>
              <Landmark className="size-4" />
              <span>Extrase bancare</span>
            </CommandItem>
            <CommandItem onSelect={() => go("/banca/tranzactii/")}>
              <Landmark className="size-4" />
              <span>Tranzacții bancare</span>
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
        </CommandList>
      </CommandDialog>

      <FlashToasts />
      <Toaster richColors position="top-right" />
    </SidebarProvider>
  )
}
