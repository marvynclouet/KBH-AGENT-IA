'use client'

import { useEffect, useState } from 'react'
import { api, Pricing, Client } from '@/lib/api'
import { Plus, Pencil, Trash2, Check, X, Users, Tag } from 'lucide-react'
import clsx from 'clsx'

// ── Pricing Editor ─────────────────────────────────────────────────────────

function PricingRow({
  item,
  onSave,
  onDelete,
}: {
  item: Pricing
  onSave: (id: string, data: Omit<Pricing, 'id' | 'options'>) => Promise<void>
  onDelete: (id: string) => Promise<void>
}) {
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState({
    category: item.category,
    service_name: item.service_name,
    unit: item.unit ?? '',
    base_price: item.base_price,
    description: item.description ?? '',
  })
  const [saving, setSaving] = useState(false)

  const handleSave = async () => {
    setSaving(true)
    await onSave(item.id, { ...form, base_price: Number(form.base_price) })
    setSaving(false)
    setEditing(false)
  }

  if (editing) {
    return (
      <tr className="bg-blue-50">
        <td className="px-4 py-2"><input className="w-full text-xs border rounded px-2 py-1" value={form.category} onChange={e => setForm(f => ({ ...f, category: e.target.value }))} /></td>
        <td className="px-4 py-2"><input className="w-full text-xs border rounded px-2 py-1" value={form.service_name} onChange={e => setForm(f => ({ ...f, service_name: e.target.value }))} /></td>
        <td className="px-4 py-2"><input className="w-24 text-xs border rounded px-2 py-1" value={form.unit} onChange={e => setForm(f => ({ ...f, unit: e.target.value }))} /></td>
        <td className="px-4 py-2"><input type="number" className="w-24 text-xs border rounded px-2 py-1" value={form.base_price} onChange={e => setForm(f => ({ ...f, base_price: Number(e.target.value) }))} /></td>
        <td className="px-4 py-2"><input className="w-full text-xs border rounded px-2 py-1" value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} /></td>
        <td className="px-4 py-2">
          <div className="flex gap-1">
            <button onClick={handleSave} disabled={saving} className="p-1 rounded text-green-600 hover:bg-green-100">
              <Check size={14} />
            </button>
            <button onClick={() => setEditing(false)} className="p-1 rounded text-gray-400 hover:bg-gray-100">
              <X size={14} />
            </button>
          </div>
        </td>
      </tr>
    )
  }

  return (
    <tr className="hover:bg-gray-50 transition-colors">
      <td className="px-4 py-3 text-xs text-gray-500">
        <span className="px-2 py-0.5 bg-gray-100 rounded-full">{item.category}</span>
      </td>
      <td className="px-4 py-3 text-sm font-medium text-gray-800">{item.service_name}</td>
      <td className="px-4 py-3 text-xs text-gray-500">{item.unit ?? '—'}</td>
      <td className="px-4 py-3 text-sm font-semibold text-gray-800">
        {item.base_price.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}
      </td>
      <td className="px-4 py-3 text-xs text-gray-400 max-w-xs truncate">{item.description ?? '—'}</td>
      <td className="px-4 py-3">
        <div className="flex gap-1">
          <button onClick={() => setEditing(true)} className="p-1 rounded text-gray-400 hover:text-kbh hover:bg-gray-100">
            <Pencil size={13} />
          </button>
          <button onClick={() => onDelete(item.id)} className="p-1 rounded text-gray-400 hover:text-red-500 hover:bg-red-50">
            <Trash2 size={13} />
          </button>
        </div>
      </td>
    </tr>
  )
}

// ── Client Card ────────────────────────────────────────────────────────────

function ClientCard({ client }: { client: Client }) {
  return (
    <div className="flex items-center justify-between p-3 rounded-lg border border-gray-100 hover:border-gray-200 transition-colors">
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-full bg-kbh flex items-center justify-center text-white text-xs font-bold">
          {client.name.charAt(0).toUpperCase()}
        </div>
        <div>
          <p className="text-sm font-medium text-gray-800">{client.name}</p>
          <p className="text-xs text-gray-400">
            {client.company && `${client.company} · `}{client.type ?? 'non précisé'}
          </p>
        </div>
      </div>
      <div className="text-right">
        {client.email && <p className="text-xs text-gray-400">{client.email}</p>}
        {client.metricool_profile_id && (
          <p className="text-xs text-green-600 mt-0.5">Metricool ✓</p>
        )}
      </div>
    </div>
  )
}

// ── Add client form ────────────────────────────────────────────────────────

const EMPTY_CLIENT = { name: '', email: '', phone: '', company: '', type: '', metricool_profile_id: '', notes: '' }

function AddClientForm({ onAdd }: { onAdd: (c: typeof EMPTY_CLIENT) => Promise<void> }) {
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState(EMPTY_CLIENT)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async () => {
    if (!form.name.trim()) return
    setSaving(true)
    await onAdd(form)
    setSaving(false)
    setForm(EMPTY_CLIENT)
    setOpen(false)
  }

  if (!open) return (
    <button onClick={() => setOpen(true)} className="flex items-center gap-1.5 text-sm text-kbh hover:underline mt-3">
      <Plus size={14} /> Ajouter un client
    </button>
  )

  return (
    <div className="mt-3 p-4 border border-dashed border-gray-200 rounded-xl bg-gray-50 space-y-2">
      <div className="grid grid-cols-2 gap-2">
        {([['name', 'Nom *'], ['company', 'Entreprise'], ['email', 'Email'], ['phone', 'Téléphone']] as [keyof typeof EMPTY_CLIENT, string][]).map(([key, label]) => (
          <div key={key}>
            <label className="text-xs text-gray-500 mb-0.5 block">{label}</label>
            <input
              className="w-full text-sm border border-gray-200 rounded px-2 py-1.5 bg-white"
              value={form[key]}
              onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
            />
          </div>
        ))}
        <div>
          <label className="text-xs text-gray-500 mb-0.5 block">Type</label>
          <select
            className="w-full text-sm border border-gray-200 rounded px-2 py-1.5 bg-white"
            value={form.type}
            onChange={e => setForm(f => ({ ...f, type: e.target.value }))}
          >
            <option value="">—</option>
            <option value="mariage">Mariage</option>
            <option value="entreprise">Entreprise</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-500 mb-0.5 block">Metricool Profile ID</label>
          <input
            className="w-full text-sm border border-gray-200 rounded px-2 py-1.5 bg-white"
            value={form.metricool_profile_id}
            onChange={e => setForm(f => ({ ...f, metricool_profile_id: e.target.value }))}
          />
        </div>
      </div>
      <div className="flex gap-2 justify-end">
        <button onClick={() => setOpen(false)} className="text-sm text-gray-500 px-3 py-1.5 hover:bg-gray-100 rounded">Annuler</button>
        <button
          onClick={handleSubmit}
          disabled={saving || !form.name.trim()}
          className="text-sm bg-kbh text-white px-4 py-1.5 rounded hover:bg-kbh-light transition-colors disabled:opacity-50"
        >
          {saving ? 'Enregistrement…' : 'Ajouter'}
        </button>
      </div>
    </div>
  )
}

// ── Page ───────────────────────────────────────────────────────────────────

export default function ConfigPage() {
  const [pricing, setPricing] = useState<Pricing[]>([])
  const [clients, setClients] = useState<Client[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.pricing.list(), api.clients.list()])
      .then(([p, c]) => { setPricing(p); setClients(c) })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  const handleSavePricing = async (id: string, data: Omit<Pricing, 'id' | 'options'>) => {
    await api.pricing.update(id, data)
    setPricing(prev => prev.map(p => p.id === id ? { ...p, ...data } : p))
  }

  const handleDeletePricing = async (id: string) => {
    if (!confirm('Supprimer ce tarif ?')) return
    await api.pricing.delete(id)
    setPricing(prev => prev.filter(p => p.id !== id))
  }

  const handleAddClient = async (data: typeof EMPTY_CLIENT) => {
    const created = await api.clients.create(data as any)
    const updated = await api.clients.list()
    setClients(updated)
  }

  if (loading) return <div className="flex items-center justify-center h-64 text-gray-400 animate-pulse">Chargement…</div>

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Configuration</h1>
        <p className="text-gray-500 text-sm mt-1">Grille tarifaire et gestion des clients</p>
      </div>

      {/* Pricing */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm mb-6">
        <div className="px-6 py-4 border-b border-gray-50 flex items-center gap-2">
          <Tag size={16} className="text-gray-400" />
          <h2 className="font-semibold text-gray-700">Grille tarifaire ({pricing.length} services)</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="text-xs text-gray-400 uppercase tracking-wide border-b border-gray-50">
                <th className="px-4 py-2 text-left font-medium">Catégorie</th>
                <th className="px-4 py-2 text-left font-medium">Service</th>
                <th className="px-4 py-2 text-left font-medium">Unité</th>
                <th className="px-4 py-2 text-left font-medium">Prix HT</th>
                <th className="px-4 py-2 text-left font-medium">Description</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {pricing.map(item => (
                <PricingRow
                  key={item.id}
                  item={item}
                  onSave={handleSavePricing}
                  onDelete={handleDeletePricing}
                />
              ))}
            </tbody>
          </table>
          {pricing.length === 0 && (
            <p className="px-6 py-8 text-sm text-gray-400 text-center">Aucun tarif configuré</p>
          )}
        </div>
      </div>

      {/* Clients */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm">
        <div className="px-6 py-4 border-b border-gray-50 flex items-center gap-2">
          <Users size={16} className="text-gray-400" />
          <h2 className="font-semibold text-gray-700">Clients ({clients.length})</h2>
        </div>
        <div className="p-6">
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {clients.length === 0 && (
              <p className="text-sm text-gray-400 text-center py-4">Aucun client enregistré</p>
            )}
            {clients.map(c => <ClientCard key={c.id} client={c} />)}
          </div>
          <AddClientForm onAdd={handleAddClient} />
        </div>
      </div>
    </div>
  )
}
