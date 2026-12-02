export interface AuthUser {
  id: number
  username: string
  fullName: string
  firstName: string
  isSuperuser: boolean
  isStaff: boolean
}

export interface Firma {
  id: number
  denumire: string
  cif: string
  cif_tva: string
  mediu_anaf: "test" | "prod"
  platitor_tva: boolean
  email_contabil: string
  dosar_trimitere_automata: boolean
}

export interface FirmaOption {
  id: number
  denumire: string
  cif_tva: string
}

export interface NavCounts {
  de_trimis?: number
  noi?: number
  fara_plata?: number
  nepotrivite?: number
  contracte?: number
}

export interface FlashMessage {
  level: string
  message: string
}

export interface SharedPageProps {
  auth: { user: AuthUser | null }
  firma: Firma | null
  firmePermise: FirmaOption[]
  navCounts: NavCounts
  csrfToken?: string
  flash?: {
    messages?: FlashMessage[]
  }
  [key: string]: unknown
}
