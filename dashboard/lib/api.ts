const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { cache: 'no-store' })
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`)
  return res.json()
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`)
  return res.json()
}

async function put<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`)
  return res.json()
}

async function patch<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { method: 'PATCH' })
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`)
  return res.json()
}

async function del<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`)
  return res.json()
}

// ── Types ──────────────────────────────────────────────────────────────────

export interface AgentStatus {
  orchestrator: string
  commercial: string
  drive: string
  social: string
}

export interface TaskLog {
  id: string
  agent: string
  action: string
  status: string
  discord_user: string | null
  duration_ms: number | null
  error_message: string | null
  created_at: string
}

export interface Quote {
  id: string
  quote_number: string
  status: string
  total_ttc: number | null
  pdf_drive_url: string | null
  created_at: string
}

export interface Invoice {
  id: string
  invoice_number: string
  status: string
  total_ttc: number | null
  due_date: string | null
  paid_at: string | null
  pdf_drive_url: string | null
  created_at: string
}

export interface ScheduledPost {
  id: string
  platform: string
  caption: string | null
  hashtags: string | null
  scheduled_at: string
  status: string
  metricool_post_id: string | null
}

export interface Pricing {
  id: string
  category: string
  service_name: string
  unit: string | null
  base_price: number
  description: string | null
  options: unknown | null
}

export interface Client {
  id: string
  name: string
  email: string | null
  phone: string | null
  company: string | null
  type: string | null
  metricool_profile_id: string | null
  notes: string | null
  created_at: string
}

// ── API calls ──────────────────────────────────────────────────────────────

export const api = {
  agents: {
    status: () => get<AgentStatus>('/api/agents/status'),
    logs: (limit = 20) => get<TaskLog[]>(`/api/agents/logs?limit=${limit}`),
  },
  quotes: {
    list: () => get<Quote[]>('/api/quotes/'),
    accept: (id: string) => post<{ invoice_number: string; drive_url: string | null }>(`/api/quotes/${id}/accept`, {}),
  },
  invoices: {
    list: () => get<Invoice[]>('/api/invoices/'),
    markPaid: (id: string) => patch<{ invoice_number: string; status: string; paid_at: string }>(`/api/invoices/${id}/mark-paid`),
  },
  posts: {
    list: () => get<ScheduledPost[]>('/api/posts/'),
  },
  pricing: {
    list: () => get<Pricing[]>('/api/pricing/'),
    create: (data: Omit<Pricing, 'id' | 'options'>) => post<Pricing>('/api/pricing/', data),
    update: (id: string, data: Omit<Pricing, 'id' | 'options'>) => put<Pricing>(`/api/pricing/${id}`, data),
    delete: (id: string) => del<{ deleted: boolean }>(`/api/pricing/${id}`),
  },
  clients: {
    list: () => get<Client[]>('/api/clients/'),
    create: (data: Omit<Client, 'id' | 'created_at'>) => post<Client>('/api/clients/', data),
  },
}
