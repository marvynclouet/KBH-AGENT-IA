'use client'

import { useEffect, useState } from 'react'
import { api, Quote, Invoice } from '@/lib/api'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts'
import { format, parseISO, getMonth, getYear } from 'date-fns'
import { fr } from 'date-fns/locale'
import { FileText, Receipt, TrendingUp, ExternalLink, Download, CheckCircle, Loader2 } from 'lucide-react'

const MOIS = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc']

const QUOTE_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: 'Brouillon', color: 'bg-gray-100 text-gray-600' },
  sent: { label: 'Envoyé', color: 'bg-blue-100 text-blue-700' },
  accepted: { label: 'Accepté', color: 'bg-green-100 text-green-700' },
  refused: { label: 'Refusé', color: 'bg-red-100 text-red-700' },
}

const INVOICE_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: 'En attente', color: 'bg-amber-100 text-amber-700' },
  paid: { label: 'Payée', color: 'bg-green-100 text-green-700' },
  overdue: { label: 'En retard', color: 'bg-red-100 text-red-700' },
}

function buildMonthlyRevenue(invoices: Invoice[]) {
  const year = new Date().getFullYear()
  const map: Record<number, number> = {}
  invoices
    .filter(i => i.status === 'paid' && i.paid_at && getYear(parseISO(i.paid_at)) === year)
    .forEach(i => {
      const m = getMonth(parseISO(i.paid_at!))
      map[m] = (map[m] ?? 0) + (i.total_ttc ?? 0)
    })
  return MOIS.map((name, idx) => ({ name, CA: Math.round(map[idx] ?? 0) }))
}

export default function CommercialPage() {
  const [quotes, setQuotes] = useState<Quote[]>([])
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [loading, setLoading] = useState(true)
  const [accepting, setAccepting] = useState<string | null>(null)
  const [paying, setPaying] = useState<string | null>(null)

  const handleMarkPaid = async (invoice: Invoice) => {
    if (!confirm(`Marquer la facture ${invoice.invoice_number} comme payée ?`)) return
    setPaying(invoice.id)
    try {
      await api.invoices.markPaid(invoice.id)
      const i = await api.invoices.list()
      setInvoices(i)
    } catch (e: unknown) {
      alert(`Erreur : ${e instanceof Error ? e.message : String(e)}`)
    } finally {
      setPaying(null)
    }
  }

  const handleAccept = async (quote: Quote) => {
    if (!confirm(`Valider le devis ${quote.quote_number} et générer la facture ?`)) return
    setAccepting(quote.id)
    try {
      const result = await api.quotes.accept(quote.id)
      alert(`Facture ${result.invoice_number} créée${result.drive_url ? ' et uploadée sur Drive ✓' : ' ✓'}`)
      const [q, i] = await Promise.all([api.quotes.list(), api.invoices.list()])
      setQuotes(q)
      setInvoices(i)
    } catch (e: unknown) {
      alert(`Erreur : ${e instanceof Error ? e.message : String(e)}`)
    } finally {
      setAccepting(null)
    }
  }

  useEffect(() => {
    Promise.all([api.quotes.list(), api.invoices.list()])
      .then(([q, i]) => { setQuotes(q); setInvoices(i) })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  const totalCA = invoices.filter(i => i.status === 'paid').reduce((s, i) => s + (i.total_ttc ?? 0), 0)
  const pending = invoices.filter(i => i.status === 'pending').reduce((s, i) => s + (i.total_ttc ?? 0), 0)
  const conversionRate = quotes.length > 0
    ? Math.round((quotes.filter(q => q.status === 'accepted').length / quotes.length) * 100)
    : 0

  const monthlyData = buildMonthlyRevenue(invoices)

  if (loading) return <div className="flex items-center justify-center h-64 text-gray-400 animate-pulse">Chargement…</div>

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Agent Commercial</h1>
        <p className="text-gray-500 text-sm mt-1">Devis, factures et chiffre d'affaires</p>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-3 gap-4 mb-8">
        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-2">
            <TrendingUp size={16} className="text-green-500" />
            <span className="text-sm text-gray-500">CA total encaissé</span>
          </div>
          <p className="text-2xl font-bold text-gray-900">
            {totalCA.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}
          </p>
        </div>
        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-2">
            <Receipt size={16} className="text-amber-500" />
            <span className="text-sm text-gray-500">En attente de paiement</span>
          </div>
          <p className="text-2xl font-bold text-gray-900">
            {pending.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}
          </p>
        </div>
        <div className="bg-white rounded-xl border border-gray-100 p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-2">
            <FileText size={16} className="text-blue-500" />
            <span className="text-sm text-gray-500">Taux de conversion</span>
          </div>
          <p className="text-2xl font-bold text-gray-900">{conversionRate}%</p>
          <p className="text-xs text-gray-400 mt-1">devis → facture</p>
        </div>
      </div>

      {/* Bar chart CA mensuel */}
      <div className="bg-white rounded-xl border border-gray-100 p-6 shadow-sm mb-8">
        <h2 className="font-semibold text-gray-700 mb-4">CA mensuel {new Date().getFullYear()} (encaissé)</h2>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={monthlyData} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#9ca3af' }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fontSize: 12, fill: '#9ca3af' }} axisLine={false} tickLine={false}
              tickFormatter={v => v === 0 ? '0' : `${(v / 1000).toFixed(0)}k€`} />
            <Tooltip
              formatter={(v: number) => [v.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' }), 'CA']}
              contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 13 }}
            />
            <Bar dataKey="CA" fill="#1A1A2E" radius={[4, 4, 0, 0]} maxBarSize={40} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Devis */}
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm">
          <div className="px-6 py-4 border-b border-gray-50 flex items-center gap-2">
            <FileText size={16} className="text-gray-400" />
            <h2 className="font-semibold text-gray-700">Devis ({quotes.length})</h2>
          </div>
          <div className="divide-y divide-gray-50 max-h-80 overflow-y-auto">
            {quotes.length === 0 && <p className="px-6 py-8 text-sm text-gray-400 text-center">Aucun devis</p>}
            {quotes.map(q => {
              const st = QUOTE_STATUS[q.status] ?? { label: q.status, color: 'bg-gray-100 text-gray-600' }
              return (
                <div key={q.id} className="flex items-center justify-between px-6 py-3">
                  <div>
                    <p className="text-sm font-medium text-gray-800">{q.quote_number}</p>
                    <p className="text-xs text-gray-400">
                      {q.created_at ? format(parseISO(q.created_at), 'dd MMM yyyy', { locale: fr }) : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full ${st.color}`}>{st.label}</span>
                    <span className="text-sm font-semibold text-gray-700">
                      {q.total_ttc != null ? q.total_ttc.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' }) : '—'}
                    </span>
                    {q.status === 'draft' || q.status === 'sent' ? (
                      <button
                        onClick={() => handleAccept(q)}
                        disabled={accepting === q.id}
                        className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-green-50 text-green-700 hover:bg-green-100 transition-colors disabled:opacity-50"
                        title="Valider → générer facture"
                      >
                        {accepting === q.id
                          ? <Loader2 size={12} className="animate-spin" />
                          : <CheckCircle size={12} />}
                        Valider
                      </button>
                    ) : null}
                    <a
                      href={`http://localhost:8000/api/quotes/${q.id}/pdf`}
                      target="_blank" rel="noreferrer"
                      className="text-gray-300 hover:text-gray-600 transition-colors"
                      title="Télécharger PDF"
                    >
                      <Download size={14} />
                    </a>
                    {q.pdf_drive_url && (
                      <a href={q.pdf_drive_url} target="_blank" rel="noreferrer" className="text-gray-300 hover:text-kbh transition-colors">
                        <ExternalLink size={14} />
                      </a>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        {/* Factures */}
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm">
          <div className="px-6 py-4 border-b border-gray-50 flex items-center gap-2">
            <Receipt size={16} className="text-gray-400" />
            <h2 className="font-semibold text-gray-700">Factures ({invoices.length})</h2>
          </div>
          <div className="divide-y divide-gray-50 max-h-80 overflow-y-auto">
            {invoices.length === 0 && <p className="px-6 py-8 text-sm text-gray-400 text-center">Aucune facture</p>}
            {invoices.map(i => {
              const st = INVOICE_STATUS[i.status] ?? { label: i.status, color: 'bg-gray-100 text-gray-600' }
              return (
                <div key={i.id} className="flex items-center justify-between px-6 py-3">
                  <div>
                    <p className="text-sm font-medium text-gray-800">{i.invoice_number}</p>
                    <p className="text-xs text-gray-400">
                      Échéance : {i.due_date ? format(parseISO(i.due_date), 'dd/MM/yyyy') : '—'}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full ${st.color}`}>{st.label}</span>
                    <span className="text-sm font-semibold text-gray-700">
                      {i.total_ttc != null ? i.total_ttc.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' }) : '—'}
                    </span>
                    {i.status === 'pending' && (
                      <button
                        onClick={() => handleMarkPaid(i)}
                        disabled={paying === i.id}
                        className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-green-50 text-green-700 hover:bg-green-100 transition-colors disabled:opacity-50"
                        title="Marquer comme payée"
                      >
                        {paying === i.id
                          ? <Loader2 size={12} className="animate-spin" />
                          : <CheckCircle size={12} />}
                        Payée
                      </button>
                    )}
                    <a
                      href={`http://localhost:8000/api/invoices/${i.id}/pdf`}
                      target="_blank" rel="noreferrer"
                      className="text-gray-300 hover:text-gray-600 transition-colors"
                      title="Télécharger PDF"
                    >
                      <Download size={14} />
                    </a>
                    {i.pdf_drive_url && (
                      <a href={i.pdf_drive_url} target="_blank" rel="noreferrer" className="text-gray-300 hover:text-kbh transition-colors">
                        <ExternalLink size={14} />
                      </a>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
