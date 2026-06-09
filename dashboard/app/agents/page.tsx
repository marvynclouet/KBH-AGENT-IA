'use client'

import { useEffect, useState, useCallback, useRef } from 'react'
import { api, TaskLog } from '@/lib/api'
import { formatDistanceToNow, parseISO } from 'date-fns'
import { fr } from 'date-fns/locale'
import {
  CheckCircle2, XCircle, Clock, Play, RefreshCw,
  TrendingUp, HardDrive, Share2, Bot, Loader2, FileText, Receipt, ChevronRight,
  FolderOpen, ExternalLink,
} from 'lucide-react'
import clsx from 'clsx'

// ── Types ──────────────────────────────────────────────────────────────────

interface AgentStat {
  total: number
  success: number
  errors: number
  last_activity: string | null
  avg_duration_ms: number
}

interface AgentStats {
  commercial?: AgentStat
  drive?: AgentStat
  social?: AgentStat
}

// ── Config agents ──────────────────────────────────────────────────────────

const AGENTS = [
  {
    key: 'commercial',
    label: 'Agent Commercial',
    description: 'Génération de devis et factures PDF via Claude',
    icon: TrendingUp,
    color: 'purple',
    actions: [
      { id: 'devis', label: 'Nouveau document', icon: Play },
    ],
  },
  {
    key: 'drive',
    label: 'Agent Drive',
    description: 'Classement automatique des fichiers Google Drive',
    icon: HardDrive,
    color: 'blue',
    actions: [
      { id: 'classify', label: 'Lancer classement', icon: Play },
      { id: 'folders', label: 'Ouvrir Drive', icon: FolderOpen },
    ],
  },
  {
    key: 'social',
    label: 'Agent Social',
    description: 'Génération de captions et scheduling Metricool',
    icon: Share2,
    color: 'pink',
    actions: [],
  },
] as const

const COLOR_MAP = {
  purple: {
    bg: 'bg-purple-50',
    icon: 'bg-purple-100 text-purple-600',
    badge: 'bg-purple-100 text-purple-700',
    btn: 'bg-purple-600 hover:bg-purple-700 text-white',
  },
  blue: {
    bg: 'bg-blue-50',
    icon: 'bg-blue-100 text-blue-600',
    badge: 'bg-blue-100 text-blue-700',
    btn: 'bg-blue-600 hover:bg-blue-700 text-white',
  },
  pink: {
    bg: 'bg-pink-50',
    icon: 'bg-pink-100 text-pink-600',
    badge: 'bg-pink-100 text-pink-700',
    btn: 'bg-pink-600 hover:bg-pink-700 text-white',
  },
}

// ── Log badge ──────────────────────────────────────────────────────────────

const STATUS_STYLE: Record<string, string> = {
  success: 'bg-green-100 text-green-700',
  error: 'bg-red-100 text-red-700',
  running: 'bg-blue-100 text-blue-700',
  partial: 'bg-amber-100 text-amber-700',
}

// ── Drive folders modal ────────────────────────────────────────────────────

function DriveFoldersModal({ onClose }: { onClose: () => void }) {
  const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'
  const [folders, setFolders] = useState<{ label: string; url: string }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    fetch(`${BASE}/api/agents/drive/folders`)
      .then(r => r.json())
      .then(data => {
        if (data.available) setFolders(data.folders)
        else setError(data.error ?? 'Drive non configuré.')
      })
      .catch(() => setError('Impossible de contacter le backend.'))
      .finally(() => setLoading(false))
  }, [BASE])

  // Labels with icons
  const icon = (label: string) => {
    if (label.includes('Classer')) return '📥'
    if (label.includes('Poster')) return '📤'
    if (label.includes('Devis')) return '📄'
    if (label.includes('Factures')) return '🧾'
    return '📁'
  }

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md">
        <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FolderOpen size={16} className="text-blue-500" />
            <h3 className="font-semibold text-gray-800">Dossiers Google Drive</h3>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>
        <div className="p-4">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-8 text-sm text-gray-400">
              <Loader2 size={16} className="animate-spin" /> Chargement…
            </div>
          ) : error ? (
            <p className="text-sm text-red-500 bg-red-50 px-3 py-2 rounded-lg">{error}</p>
          ) : (
            <div className="space-y-1.5">
              {folders.map(f => (
                <a
                  key={f.url}
                  href={f.url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-between px-4 py-3 rounded-xl hover:bg-blue-50 group transition-colors"
                >
                  <span className="flex items-center gap-3 text-sm text-gray-700 group-hover:text-blue-700">
                    <span className="text-base">{icon(f.label)}</span>
                    {f.label}
                  </span>
                  <ExternalLink size={13} className="text-gray-300 group-hover:text-blue-400" />
                </a>
              ))}
            </div>
          )}
        </div>
        <div className="px-6 py-3 border-t border-gray-100">
          <button onClick={onClose} className="w-full text-sm py-2 bg-gray-100 hover:bg-gray-200 rounded-lg text-gray-600">
            Fermer
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Generate modal ─────────────────────────────────────────────────────────

interface ClientItem { id: string; name: string; company: string | null; type: string | null }
interface QuoteItem { id: string; quote_number: string; total_ttc: number | null; status: string }
interface PricingItem { id: string; service_name: string; category: string; base_price: number; unit: string | null }
interface SelectedPresta { id: string; name: string; qty: number; unit: string | null; price: number }

const CATEGORY_LABELS: Record<string, string> = {
  mariage: 'Mariage',
  corporate: 'Corporate',
  community_management: 'Community Management',
  ads: 'Publicité / Ads',
}

function GenerateModal({ onClose }: { onClose: () => void }) {
  const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

  const [docType, setDocType] = useState<'devis' | 'facture'>('devis')
  const [clients, setClients] = useState<ClientItem[]>([])
  const [pricing, setPricing] = useState<PricingItem[]>([])
  const [pendingQuotes, setPendingQuotes] = useState<QuoteItem[]>([])
  const [selectedClient, setSelectedClient] = useState<string | null>(null)
  const [selectedQuote, setSelectedQuote] = useState<string | null>(null)
  const [selectedPrestas, setSelectedPrestas] = useState<SelectedPresta[]>([])
  const [customNote, setCustomNote] = useState('')
  const [loading, setLoading] = useState(false)
  const [fetching, setFetching] = useState(true)
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([
      fetch(`${BASE}/api/clients/`).then(r => r.json()).catch(() => []),
      fetch(`${BASE}/api/pricing/`).then(r => r.json()).catch(() => []),
      fetch(`${BASE}/api/quotes/`).then(r => r.json()).catch(() => []),
    ]).then(([c, p, q]) => {
      setClients(Array.isArray(c) ? c : [])
      setPricing(Array.isArray(p) ? p : [])
      const allQuotes: QuoteItem[] = Array.isArray(q) ? q : []
      setPendingQuotes(allQuotes.filter(qq => qq.status === 'draft' || qq.status === 'sent'))
    }).finally(() => setFetching(false))
  }, [BASE])

  const togglePresta = (item: PricingItem) => {
    setSelectedPrestas(prev => {
      const exists = prev.find(p => p.id === item.id)
      if (exists) return prev.filter(p => p.id !== item.id)
      return [...prev, { id: item.id, name: item.service_name, qty: 1, unit: item.unit, price: item.base_price }]
    })
  }

  const updateQty = (id: string, qty: number) => {
    if (qty < 1) return
    setSelectedPrestas(prev => prev.map(p => p.id === id ? { ...p, qty } : p))
  }

  const canSubmit = docType === 'devis'
    ? selectedPrestas.length > 0 || customNote.trim().length > 0
    : selectedQuote !== null

  const buildMessage = () => {
    if (docType === 'facture') return `Facture pour ${selectedQuote}`
    const lines = selectedPrestas.map(p =>
      `${p.name} ${p.qty > 1 ? `× ${p.qty} ${p.unit ?? ''}` : `(1 ${p.unit ?? 'forfait'})`}`
    )
    if (customNote.trim()) lines.push(customNote.trim())
    const desc = lines.join(', ')
    return selectedClient && selectedClient !== 'nouveau'
      ? `${desc} pour ${selectedClient}`
      : desc
  }

  const handleSubmit = async () => {
    if (!canSubmit) return
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${BASE}/api/agents/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: buildMessage(), discord_user: 'dashboard', channel_hint: 'commercial' }),
      })
      if (!res.ok) throw new Error((await res.json()).detail ?? 'Erreur inconnue')
      const data = await res.json()
      setResult({ reply: data.reply, data: data.data })
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Erreur')
    } finally {
      setLoading(false)
    }
  }

  // Group pricing by category
  const categories = Array.from(new Set(pricing.map(p => p.category)))

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-xl max-h-[92vh] flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between shrink-0">
          <h3 className="font-semibold text-gray-800">Nouveau document commercial</h3>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>

        {result ? (
          /* ── Résultat ── */
          <div className="p-6 space-y-4">
            <div className="flex items-center gap-2 text-green-700 bg-green-50 px-4 py-3 rounded-xl">
              <CheckCircle2 size={18} />
              <span className="font-medium text-sm">{String(result.reply ?? 'Document généré').split('\n')[0]}</span>
            </div>
            {result.data != null && (() => {
              const d = result.data as Record<string, unknown>
              return (
                <div className="border border-gray-100 rounded-xl p-4 space-y-2 text-sm">
                  {d.quote_number != null && (
                    <div className="flex justify-between">
                      <span className="text-gray-400">Devis</span>
                      <span className="font-mono font-semibold text-purple-700">{String(d.quote_number)}</span>
                    </div>
                  )}
                  {d.invoice_number != null && (
                    <div className="flex justify-between">
                      <span className="text-gray-400">Facture</span>
                      <span className="font-mono font-semibold text-green-700">{String(d.invoice_number)}</span>
                    </div>
                  )}
                  {d.total_ttc != null && (
                    <div className="flex justify-between font-bold">
                      <span>Total TTC</span>
                      <span className="text-purple-700">{Number(d.total_ttc).toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}</span>
                    </div>
                  )}
                  {d.drive_url != null && (
                    <a href={String(d.drive_url)} target="_blank" rel="noreferrer"
                      className="block text-blue-500 underline truncate text-xs mt-2">
                      Ouvrir sur Drive →
                    </a>
                  )}
                </div>
              )
            })()}
            <button onClick={onClose} className="w-full text-sm py-2 bg-gray-100 hover:bg-gray-200 rounded-lg text-gray-700">
              Fermer
            </button>
          </div>
        ) : (
          <div className="overflow-y-auto flex-1 p-6 space-y-5">
            {/* Type selector */}
            <div className="grid grid-cols-2 gap-3">
              {(['devis', 'facture'] as const).map(type => (
                <button
                  key={type}
                  onClick={() => setDocType(type)}
                  className={clsx(
                    'flex items-center gap-3 px-4 py-3 rounded-xl border-2 transition-all text-left',
                    docType === type
                      ? type === 'devis' ? 'border-purple-400 bg-purple-50 text-purple-700' : 'border-green-400 bg-green-50 text-green-700'
                      : 'border-gray-200 text-gray-500 hover:border-gray-300'
                  )}
                >
                  {type === 'devis' ? <FileText size={18} /> : <Receipt size={18} />}
                  <div>
                    <p className="text-sm font-semibold capitalize">{type}</p>
                    <p className="text-xs opacity-70">{type === 'devis' ? 'Nouveau document' : 'Depuis un devis'}</p>
                  </div>
                </button>
              ))}
            </div>

            {docType === 'devis' ? (
              <>
                {/* Client */}
                <div>
                  <label className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2 block">Client</label>
                  {fetching ? (
                    <div className="flex items-center gap-2 text-xs text-gray-400"><Loader2 size={12} className="animate-spin" /> Chargement…</div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {clients.map(c => (
                        <button
                          key={c.id}
                          onClick={() => setSelectedClient(selectedClient === c.name ? null : c.name)}
                          className={clsx(
                            'flex flex-col items-start px-3 py-2 rounded-xl border text-left transition-all',
                            selectedClient === c.name ? 'border-purple-400 bg-purple-50' : 'border-gray-200 hover:border-gray-300'
                          )}
                        >
                          <span className="text-xs font-semibold text-gray-800">{c.name}</span>
                          {(c.company || c.type) && <span className="text-xs text-gray-400">{c.company ?? c.type}</span>}
                        </button>
                      ))}
                      <button
                        onClick={() => setSelectedClient(selectedClient === 'nouveau' ? null : 'nouveau')}
                        className={clsx(
                          'px-3 py-2 rounded-xl border text-left transition-all',
                          selectedClient === 'nouveau' ? 'border-gray-400 bg-gray-50' : 'border-dashed border-gray-300 hover:border-gray-400'
                        )}
                      >
                        <span className="text-xs font-semibold text-gray-500">+ Nouveau client</span>
                      </button>
                    </div>
                  )}
                </div>

                {/* Prestations catalogue */}
                <div>
                  <label className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2 block">Prestations</label>
                  {fetching ? (
                    <div className="flex items-center gap-2 text-xs text-gray-400"><Loader2 size={12} className="animate-spin" /> Chargement…</div>
                  ) : (
                    <div className="space-y-3">
                      {categories.map(cat => (
                        <div key={cat}>
                          <p className="text-xs text-gray-400 font-medium mb-1.5">
                            {CATEGORY_LABELS[cat] ?? cat}
                          </p>
                          <div className="flex flex-wrap gap-2">
                            {pricing.filter(p => p.category === cat).map(item => {
                              const sel = selectedPrestas.find(s => s.id === item.id)
                              return (
                                <button
                                  key={item.id}
                                  onClick={() => togglePresta(item)}
                                  className={clsx(
                                    'flex flex-col items-start px-3 py-2 rounded-xl border text-left transition-all',
                                    sel ? 'border-purple-400 bg-purple-50' : 'border-gray-200 hover:border-gray-300'
                                  )}
                                >
                                  <span className="text-xs font-semibold text-gray-800">{item.service_name}</span>
                                  <span className="text-xs text-gray-400">{item.base_price}€ / {item.unit ?? 'forfait'}</span>
                                </button>
                              )
                            })}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Quantités pour les prestations sélectionnées */}
                {selectedPrestas.length > 0 && (
                  <div className="bg-purple-50 border border-purple-100 rounded-xl p-3 space-y-2">
                    <p className="text-xs font-semibold text-purple-600 mb-2">Quantités</p>
                    {selectedPrestas.map(p => (
                      <div key={p.id} className="flex items-center justify-between gap-3">
                        <span className="text-xs text-gray-700 flex-1 truncate">{p.name}</span>
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => updateQty(p.id, p.qty - 1)}
                            className="w-6 h-6 rounded-lg bg-white border border-gray-200 text-gray-600 hover:bg-gray-50 text-xs font-bold flex items-center justify-center"
                          >−</button>
                          <span className="text-xs font-semibold w-6 text-center">{p.qty}</span>
                          <button
                            onClick={() => updateQty(p.id, p.qty + 1)}
                            className="w-6 h-6 rounded-lg bg-white border border-gray-200 text-gray-600 hover:bg-gray-50 text-xs font-bold flex items-center justify-center"
                          >+</button>
                          <span className="text-xs text-gray-400 w-10">{p.unit ?? 'forfait'}</span>
                        </div>
                        <button
                          onClick={() => setSelectedPrestas(prev => prev.filter(s => s.id !== p.id))}
                          className="text-gray-300 hover:text-red-400 text-sm leading-none"
                        >×</button>
                      </div>
                    ))}
                  </div>
                )}

                {/* Note custom */}
                <div>
                  <label className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1.5 block">
                    Prestation custom / notes
                  </label>
                  <input
                    type="text"
                    className="w-full border border-gray-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-purple-300"
                    placeholder="Ex : livraison sous 3 semaines, retouches illimitées…"
                    value={customNote}
                    onChange={e => setCustomNote(e.target.value)}
                  />
                </div>
              </>
            ) : (
              /* Facture */
              <div>
                <label className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2 block">Devis à facturer</label>
                {fetching ? (
                  <div className="flex items-center gap-2 text-xs text-gray-400"><Loader2 size={12} className="animate-spin" /> Chargement…</div>
                ) : pendingQuotes.length === 0 ? (
                  <p className="text-sm text-gray-400 italic">Aucun devis en attente.</p>
                ) : (
                  <div className="space-y-2">
                    {pendingQuotes.map(q => (
                      <button
                        key={q.id}
                        onClick={() => setSelectedQuote(selectedQuote === q.quote_number ? null : q.quote_number)}
                        className={clsx(
                          'w-full flex items-center justify-between px-4 py-3 rounded-xl border transition-all',
                          selectedQuote === q.quote_number ? 'border-green-400 bg-green-50' : 'border-gray-200 hover:border-gray-300'
                        )}
                      >
                        <span className="text-sm font-mono font-semibold text-gray-700">{q.quote_number}</span>
                        <div className="flex items-center gap-2">
                          {q.total_ttc != null && (
                            <span className="text-sm font-medium text-gray-500">
                              {Number(q.total_ttc).toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}
                            </span>
                          )}
                          <ChevronRight size={14} className="text-gray-300" />
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {error && <p className="text-sm text-red-500 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
          </div>
        )}

        {/* Footer */}
        {!result && (
          <div className="px-6 py-4 border-t border-gray-100 flex gap-3 justify-end shrink-0">
            <button onClick={onClose} className="text-sm px-4 py-2 text-gray-500 hover:bg-gray-100 rounded-lg">
              Annuler
            </button>
            <button
              onClick={handleSubmit}
              disabled={loading || !canSubmit}
              className={clsx(
                'text-sm px-5 py-2 rounded-lg text-white disabled:opacity-50 flex items-center gap-2 transition-colors',
                docType === 'devis' ? 'bg-purple-600 hover:bg-purple-700' : 'bg-green-600 hover:bg-green-700'
              )}
            >
              {loading && <Loader2 size={14} className="animate-spin" />}
              {loading ? 'Génération…' : docType === 'devis' ? 'Générer le devis' : 'Générer la facture'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

// ── Agent Card ─────────────────────────────────────────────────────────────

function AgentCard({
  agent,
  stat,
  logs,
  onAction,
}: {
  agent: typeof AGENTS[number]
  stat: AgentStat | undefined
  logs: TaskLog[]
  onAction: (agentKey: string, actionId: string) => void
}) {
  const colors = COLOR_MAP[agent.color]
  const Icon = agent.icon
  const total = stat?.total ?? 0
  const successRate = total > 0 ? Math.round(((stat?.success ?? 0) / total) * 100) : null
  const hasErrors = (stat?.errors ?? 0) > 0

  return (
    <div className={clsx('rounded-2xl border border-gray-100 shadow-sm overflow-hidden')}>
      {/* Header */}
      <div className={clsx('p-5', colors.bg)}>
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className={clsx('p-2.5 rounded-xl', colors.icon)}>
              <Icon size={20} />
            </div>
            <div>
              <h3 className="font-semibold text-gray-900">{agent.label}</h3>
              <p className="text-xs text-gray-500 mt-0.5">{agent.description}</p>
            </div>
          </div>
          <span className={clsx('text-xs font-semibold px-2.5 py-1 rounded-full', colors.badge)}>
            Opérationnel
          </span>
        </div>
      </div>

      {/* Stats */}
      <div className="bg-white px-5 py-4 grid grid-cols-3 gap-4 border-b border-gray-50">
        <div className="text-center">
          <p className="text-2xl font-bold text-gray-800">{total}</p>
          <p className="text-xs text-gray-400 mt-0.5">Actions</p>
        </div>
        <div className="text-center">
          <p className={clsx('text-2xl font-bold', successRate !== null ? 'text-green-600' : 'text-gray-300')}>
            {successRate !== null ? `${successRate}%` : '—'}
          </p>
          <p className="text-xs text-gray-400 mt-0.5">Succès</p>
        </div>
        <div className="text-center">
          <p className={clsx('text-2xl font-bold', hasErrors ? 'text-red-500' : 'text-gray-300')}>
            {stat?.errors ?? 0}
          </p>
          <p className="text-xs text-gray-400 mt-0.5">Erreurs</p>
        </div>
      </div>

      {/* Dernière activité */}
      {stat?.last_activity && (
        <div className="bg-white px-5 py-2 border-b border-gray-50">
          <p className="text-xs text-gray-400">
            Dernière activité :{' '}
            <span className="text-gray-600 font-medium">
              {formatDistanceToNow(parseISO(stat.last_activity), { addSuffix: true, locale: fr })}
            </span>
            {stat.avg_duration_ms > 0 && (
              <span className="ml-2 text-gray-400">· moy. {stat.avg_duration_ms}ms</span>
            )}
          </p>
        </div>
      )}

      {/* Logs récents */}
      <div className="bg-white px-5 py-3">
        <p className="text-xs font-medium text-gray-400 uppercase tracking-wide mb-2">Activité récente</p>
        {logs.length === 0 ? (
          <p className="text-xs text-gray-300 italic">Aucune activité</p>
        ) : (
          <div className="space-y-1.5">
            {logs.map(log => (
              <div key={log.id} className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  {log.status === 'success'
                    ? <CheckCircle2 size={12} className="text-green-500 shrink-0" />
                    : log.status === 'error'
                      ? <XCircle size={12} className="text-red-400 shrink-0" />
                      : <Clock size={12} className="text-amber-400 shrink-0" />
                  }
                  <span className="text-xs text-gray-600 truncate">{log.action}</span>
                  {log.discord_user && log.discord_user !== 'dashboard' && (
                    <span className="text-xs text-gray-300 shrink-0">@{log.discord_user.split('#')[0]}</span>
                  )}
                </div>
                <span className="text-xs text-gray-300 shrink-0">
                  {log.created_at
                    ? formatDistanceToNow(parseISO(log.created_at), { addSuffix: true, locale: fr })
                    : ''}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Actions */}
      {agent.actions.length > 0 && (
        <div className="bg-gray-50 px-5 py-3 flex gap-2 flex-wrap">
          {agent.actions.map(action => {
            const ActionIcon = action.icon
            return (
              <button
                key={action.id}
                onClick={() => onAction(agent.key, action.id)}
                className={clsx('flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg font-medium transition-colors', colors.btn)}
              >
                <ActionIcon size={12} />
                {action.label}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}

// ── Live log entry ─────────────────────────────────────────────────────────

interface LiveEntry {
  ts: string
  text: string
  type: 'info' | 'success' | 'error' | 'step'
}

// ── Page ───────────────────────────────────────────────────────────────────

export default function AgentsPage() {
  const [stats, setStats] = useState<AgentStats>({})
  const [logs, setLogs] = useState<TaskLog[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [showModal, setShowModal] = useState(false)
  const [showFoldersModal, setShowFoldersModal] = useState(false)
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [actionResult, setActionResult] = useState<{ agent: string; msg: string; ok: boolean } | null>(null)
  const [liveLog, setLiveLog] = useState<LiveEntry[]>([])
  const [liveRunning, setLiveRunning] = useState(false)
  const liveRef = useRef<HTMLDivElement>(null)

  const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

  const addLive = useCallback((text: string, type: LiveEntry['type'] = 'info') => {
    const ts = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    setLiveLog(prev => [...prev, { ts, text, type }])
  }, [])

  // Scroll automatique du live log
  useEffect(() => {
    liveRef.current?.scrollTo({ top: liveRef.current.scrollHeight, behavior: 'smooth' })
  }, [liveLog])

  const fetchData = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    else setRefreshing(true)
    try {
      const [s, l] = await Promise.all([
        fetch(`${BASE}/api/agents/stats`).then(r => r.json()),
        api.agents.logs(30),
      ])
      setStats(s)
      setLogs(l)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [BASE])

  useEffect(() => { fetchData() }, [fetchData])

  // Auto-refresh toutes les 30s
  useEffect(() => {
    const interval = setInterval(() => fetchData(true), 30000)
    return () => clearInterval(interval)
  }, [fetchData])

  // Polling des logs pendant exécution d'un job
  const pollLogs = useCallback(async (agentKey: string, since: number) => {
    try {
      const fresh = await api.agents.logs(10)
      const newLogs = fresh.filter(l =>
        l.agent === agentKey &&
        l.created_at &&
        new Date(l.created_at).getTime() > since
      )
      for (const l of newLogs) {
        if (l.status === 'success') addLive(`✓ ${l.action} terminé${l.duration_ms ? ` (${l.duration_ms}ms)` : ''}`, 'success')
        else if (l.status === 'error') addLive(`✗ ${l.action} — ${l.error_message ?? 'erreur'}`, 'error')
        else addLive(`${l.action}`, 'step')
      }
    } catch { /* ignore */ }
  }, [addLive])

  const handleAction = async (agentKey: string, actionId: string) => {
    if (agentKey === 'commercial' && actionId === 'devis') {
      setShowModal(true)
      return
    }

    if (agentKey === 'drive' && actionId === 'folders') {
      setShowFoldersModal(true)
      return
    }

    if (agentKey === 'drive' && actionId === 'classify') {
      setActionLoading('drive-classify')
      setActionResult(null)
      setLiveLog([])
      setLiveRunning(true)
      const startTs = Date.now()

      addLive('Connexion à Google Drive…', 'info')
      addLive('Scan du dossier À_Classer…', 'step')

      // Polling pendant l'exécution
      const pollInterval = setInterval(() => pollLogs('drive', startTs), 1500)

      try {
        const res = await fetch(`${BASE}/api/agents/drive/classify`, { method: 'POST' })
        const data = await res.json()
        clearInterval(pollInterval)

        if (data.status === 'error') {
          addLive(data.message ?? 'Erreur inconnue', 'error')
          setActionResult({ agent: 'drive', ok: false, msg: data.message })
        } else {
          const n = data.classified ?? 0
          if (n === 0) {
            addLive('Dossier À_Classer vide — rien à traiter.', 'info')
          } else {
            for (const r of (data.results ?? [])) {
              addLive(`→ ${r.file} → ${r.destination} (${Math.round(r.confidence * 100)}%)`, 'step')
            }
            addLive(`${n} fichier(s) classé(s) avec succès`, 'success')
          }
          setActionResult({
            agent: 'drive',
            ok: true,
            msg: `${n} fichier(s) classé(s)${data.errors ? `, ${data.errors} erreur(s)` : ''}`,
          })
        }
        await fetchData(true)
      } catch {
        clearInterval(pollInterval)
        addLive('Erreur de connexion au backend', 'error')
        setActionResult({ agent: 'drive', ok: false, msg: 'Erreur de connexion au backend' })
      } finally {
        setActionLoading(null)
        setLiveRunning(false)
      }
    }
  }

  const logsBy = (agentKey: string) => logs.filter(l => l.agent === agentKey).slice(0, 5)

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-400 animate-pulse">
        Chargement…
      </div>
    )
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Agents IA</h1>
          <p className="text-gray-500 text-sm mt-1">Statut, statistiques et actions manuelles</p>
        </div>
        <button
          onClick={() => fetchData(true)}
          className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700 px-3 py-2 rounded-lg hover:bg-gray-100 transition-colors"
        >
          <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} />
          Actualiser
        </button>
      </div>

      {/* Orchestrateur */}
      <div className="bg-kbh text-white rounded-2xl p-5 mb-6 flex items-center gap-4">
        <div className="p-3 bg-white/10 rounded-xl">
          <Bot size={22} />
        </div>
        <div className="flex-1">
          <h3 className="font-semibold">Orchestrateur</h3>
          <p className="text-white/60 text-sm">Analyse les messages Discord et route vers le bon agent via Claude</p>
        </div>
        <span className="text-xs bg-green-400/20 text-green-300 font-semibold px-3 py-1.5 rounded-full">
          Opérationnel
        </span>
      </div>

      {/* Live log terminal */}
      {liveLog.length > 0 && (
        <div className="mb-6 bg-gray-950 rounded-2xl overflow-hidden border border-gray-800">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-gray-800">
            <div className="flex items-center gap-2">
              {liveRunning
                ? <Loader2 size={13} className="animate-spin text-blue-400" />
                : <CheckCircle2 size={13} className="text-green-400" />}
              <span className="text-xs font-mono text-gray-400">
                {liveRunning ? 'Agent en cours d\'exécution…' : 'Exécution terminée'}
              </span>
            </div>
            <button
              onClick={() => setLiveLog([])}
              className="text-xs text-gray-600 hover:text-gray-400"
            >
              ×
            </button>
          </div>
          <div
            ref={liveRef}
            className="px-4 py-3 space-y-1 max-h-48 overflow-y-auto font-mono text-xs"
          >
            {liveLog.map((entry, i) => (
              <div key={i} className="flex gap-3">
                <span className="text-gray-600 shrink-0">{entry.ts}</span>
                <span className={clsx(
                  entry.type === 'success' && 'text-green-400',
                  entry.type === 'error' && 'text-red-400',
                  entry.type === 'step' && 'text-blue-300',
                  entry.type === 'info' && 'text-gray-400',
                )}>
                  {entry.text}
                </span>
              </div>
            ))}
            {liveRunning && (
              <div className="flex gap-3">
                <span className="text-gray-600">...</span>
                <span className="text-gray-500 animate-pulse">▌</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Résultat action */}
      {actionResult && !liveRunning && (
        <div className={clsx(
          'mb-5 px-4 py-3 rounded-xl text-sm flex items-center gap-2',
          actionResult.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-600'
        )}>
          {actionResult.ok ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
          <span>{actionResult.msg}</span>
          <button onClick={() => setActionResult(null)} className="ml-auto text-xs opacity-60 hover:opacity-100">×</button>
        </div>
      )}

      {/* Agent cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {AGENTS.map(agent => (
          <AgentCard
            key={agent.key}
            agent={agent}
            stat={stats[agent.key as keyof AgentStats]}
            logs={logsBy(agent.key)}
            onAction={handleAction}
          />
        ))}
      </div>

      {/* Modale génération */}
      {showModal && (
        <GenerateModal
          onClose={() => { setShowModal(false); fetchData(true) }}
        />
      )}

      {/* Modale dossiers Drive */}
      {showFoldersModal && (
        <DriveFoldersModal onClose={() => setShowFoldersModal(false)} />
      )}
    </div>
  )
}
