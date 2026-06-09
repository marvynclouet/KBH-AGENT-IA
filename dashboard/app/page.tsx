'use client'

import { useEffect, useState } from 'react'
import { api, AgentStatus, TaskLog, Quote, Invoice, ScheduledPost } from '@/lib/api'
import { CheckCircle, AlertCircle, Clock, FileText, Receipt, Calendar, Activity, HardDrive, ExternalLink, Loader2 } from 'lucide-react'
import { format, parseISO, isThisMonth, isThisWeek } from 'date-fns'
import { fr } from 'date-fns/locale'

const FOLDER_ICONS: Record<string, string> = {
  'À_Classer': '📥',
  'À_Poster': '📤',
  'Devis': '📄',
  'Factures': '🧾',
  'KBH': '📁',
}
function folderIcon(label: string) {
  for (const [k, v] of Object.entries(FOLDER_ICONS)) {
    if (label.includes(k)) return v
  }
  return '📁'
}

interface DriveFolder { label: string; url: string }

const AGENT_LABELS: Record<string, string> = {
  orchestrator: 'Orchestrateur',
  commercial: 'Agent Commercial',
  drive: 'Agent Drive',
  social: 'Agent Social',
}

const STATUS_BADGE: Record<string, { label: string; color: string }> = {
  success: { label: 'Succès', color: 'bg-green-100 text-green-700' },
  running: { label: 'En cours', color: 'bg-blue-100 text-blue-700' },
  error: { label: 'Erreur', color: 'bg-red-100 text-red-700' },
  partial: { label: 'Partiel', color: 'bg-amber-100 text-amber-700' },
}

const LOG_AGENT_COLOR: Record<string, string> = {
  commercial: 'bg-purple-100 text-purple-700',
  drive: 'bg-blue-100 text-blue-700',
  social: 'bg-pink-100 text-pink-700',
}

export default function DashboardPage() {
  const [status, setStatus] = useState<AgentStatus | null>(null)
  const [logs, setLogs] = useState<TaskLog[]>([])
  const [quotes, setQuotes] = useState<Quote[]>([])
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [posts, setPosts] = useState<ScheduledPost[]>([])
  const [loading, setLoading] = useState(true)
  const [driveFolders, setDriveFolders] = useState<DriveFolder[]>([])
  const [driveFoldersLoading, setDriveFoldersLoading] = useState(true)

  const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

  useEffect(() => {
    Promise.all([
      api.agents.status(),
      api.agents.logs(10),
      api.quotes.list(),
      api.invoices.list(),
      api.posts.list(),
    ]).then(([s, l, q, i, p]) => {
      setStatus(s)
      setLogs(l)
      setQuotes(q)
      setInvoices(i)
      setPosts(p)
    }).catch(console.error).finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    fetch(`${BASE}/api/agents/drive/folders`)
      .then(r => r.json())
      .then(data => { if (data.available) setDriveFolders(data.folders) })
      .catch(() => {})
      .finally(() => setDriveFoldersLoading(false))
  }, [BASE])

  const quotesThisMonth = quotes.filter(q => q.created_at && isThisMonth(parseISO(q.created_at))).length
  const revenueThisMonth = invoices
    .filter(i => i.created_at && isThisMonth(parseISO(i.created_at)) && i.status === 'paid')
    .reduce((sum, i) => sum + (i.total_ttc ?? 0), 0)
  const postsThisWeek = posts.filter(p => p.scheduled_at && isThisWeek(parseISO(p.scheduled_at))).length

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full min-h-screen">
        <div className="animate-pulse text-gray-400">Chargement…</div>
      </div>
    )
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Vue globale</h1>
        <p className="text-gray-500 text-sm mt-1">Statut des agents et activité récente</p>
      </div>

      {/* Agent status cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {status && Object.entries(AGENT_LABELS).map(([key, label]) => {
          const isOk = (status as unknown as Record<string, string>)[key] === 'operational'
          return (
            <div key={key} className="bg-white rounded-xl border border-gray-100 p-4 shadow-sm">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-gray-400 font-medium uppercase tracking-wide">{label}</span>
                {isOk
                  ? <CheckCircle size={16} className="text-green-500" />
                  : <AlertCircle size={16} className="text-amber-500" />
                }
              </div>
              <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${isOk ? 'bg-green-50 text-green-700' : 'bg-amber-50 text-amber-700'}`}>
                {isOk ? 'Opérationnel' : 'En attente'}
              </span>
            </div>
          )
        })}
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-3 gap-4 mb-8">
        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="p-2 bg-purple-50 rounded-lg">
              <FileText size={18} className="text-purple-600" />
            </div>
            <span className="text-sm text-gray-500">Devis ce mois</span>
          </div>
          <p className="text-3xl font-bold text-gray-900">{quotesThisMonth}</p>
        </div>

        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="p-2 bg-green-50 rounded-lg">
              <Receipt size={18} className="text-green-600" />
            </div>
            <span className="text-sm text-gray-500">CA encaissé (mois)</span>
          </div>
          <p className="text-3xl font-bold text-gray-900">
            {revenueThisMonth.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="p-2 bg-pink-50 rounded-lg">
              <Calendar size={18} className="text-pink-600" />
            </div>
            <span className="text-sm text-gray-500">Posts cette semaine</span>
          </div>
          <p className="text-3xl font-bold text-gray-900">{postsThisWeek}</p>
        </div>
      </div>

      {/* Drive folders */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm mb-8">
        <div className="flex items-center gap-2 px-6 py-4 border-b border-gray-50">
          <HardDrive size={16} className="text-blue-500" />
          <h2 className="font-semibold text-gray-700">Dossiers Google Drive</h2>
        </div>
        <div className="px-4 py-3">
          {driveFoldersLoading ? (
            <div className="flex items-center gap-2 py-4 text-sm text-gray-400 px-2">
              <Loader2 size={14} className="animate-spin" /> Chargement…
            </div>
          ) : driveFolders.length === 0 ? (
            <p className="px-2 py-4 text-sm text-gray-400 italic">Drive non configuré.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {driveFolders.map(f => (
                <a
                  key={f.url}
                  href={f.url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 hover:border-blue-300 hover:bg-blue-50 group transition-all"
                >
                  <span className="text-base leading-none">{folderIcon(f.label)}</span>
                  <span className="text-sm text-gray-700 group-hover:text-blue-700 font-medium">{f.label}</span>
                  <ExternalLink size={11} className="text-gray-300 group-hover:text-blue-400" />
                </a>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Activity feed */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm">
        <div className="flex items-center gap-2 px-6 py-4 border-b border-gray-50">
          <Activity size={16} className="text-gray-400" />
          <h2 className="font-semibold text-gray-700">Activité récente</h2>
        </div>
        <div className="divide-y divide-gray-50">
          {logs.length === 0 && (
            <p className="px-6 py-8 text-sm text-gray-400 text-center">Aucune activité enregistrée</p>
          )}
          {logs.map(log => {
            const badge = STATUS_BADGE[log.status] ?? { label: log.status, color: 'bg-gray-100 text-gray-600' }
            const agentColor = LOG_AGENT_COLOR[log.agent] ?? 'bg-gray-100 text-gray-600'
            return (
              <div key={log.id} className="flex items-center gap-4 px-6 py-3">
                <div className="flex gap-2 items-center min-w-0 flex-1">
                  <span className={`text-xs font-medium px-2 py-0.5 rounded-full shrink-0 ${agentColor}`}>
                    {log.agent}
                  </span>
                  <span className="text-sm text-gray-700 truncate">{log.action}</span>
                  {log.discord_user && (
                    <span className="text-xs text-gray-400 shrink-0">@{log.discord_user.split('#')[0]}</span>
                  )}
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className={`text-xs px-2 py-0.5 rounded-full ${badge.color}`}>{badge.label}</span>
                  {log.duration_ms && (
                    <span className="text-xs text-gray-300 flex items-center gap-1">
                      <Clock size={11} />{log.duration_ms}ms
                    </span>
                  )}
                  <span className="text-xs text-gray-300">
                    {log.created_at ? format(parseISO(log.created_at), 'dd/MM HH:mm', { locale: fr }) : ''}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
