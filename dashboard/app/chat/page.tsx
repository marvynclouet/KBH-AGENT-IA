'use client'

import { useState, useRef, useEffect } from 'react'
import { Send, Loader2, Bot, User, FileText, HardDrive, Share2, RotateCcw } from 'lucide-react'
import clsx from 'clsx'

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

type AgentKey = 'orchestrator' | 'commercial' | 'drive' | 'social'

const AGENTS: { key: AgentKey; label: string; color: string; bg: string; Icon: React.ElementType; hint?: string; welcome: string }[] = [
  {
    key: 'orchestrator',
    label: 'Orchestrateur',
    color: 'text-gray-600',
    bg: 'bg-gray-100',
    Icon: Bot,
    welcome: "Bonjour ! Je gère l'ensemble du logiciel KBH. Je peux : créer/modifier des clients, ajouter des services à la grille tarifaire, générer des rapports CA, lister les devis en attente, lancer le classement Drive, générer des devis/factures… Dis-moi ce que tu veux faire.",
  },
  {
    key: 'commercial',
    label: 'Commercial',
    color: 'text-purple-600',
    bg: 'bg-purple-50',
    Icon: FileText,
    hint: 'commercial',
    welcome: "Agent Commercial à votre service. Je génère vos devis et factures PDF. Décrivez la prestation souhaitée.",
  },
  {
    key: 'drive',
    label: 'Drive',
    color: 'text-blue-600',
    bg: 'bg-blue-50',
    Icon: HardDrive,
    hint: 'drive',
    welcome: "Agent Drive prêt. Je classe vos fichiers Google Drive automatiquement. Déposez vos fichiers dans le dossier 'À_Classer' puis lancez le classement.",
  },
  {
    key: 'social',
    label: 'Social',
    color: 'text-pink-600',
    bg: 'bg-pink-50',
    Icon: Share2,
    hint: 'social',
    welcome: "Agent Social disponible. Je programme vos posts sur Instagram, LinkedIn, TikTok… Décris le contenu, la plateforme et la date souhaitée.",
  },
]

const SUGGESTIONS: Record<AgentKey, string[]> = {
  orchestrator: [
    'Donne-moi le rapport CA du mois',
    'Ajoute un client : Marie Dupont, marie@example.com, particulier',
    'Liste tous mes clients',
    'Ajoute un service : Drone 4K, 300€/heure, catégorie corporate',
    'Quels sont les devis en attente ?',
    'Modifie le prix de la séance photo corporate à 150€/heure',
  ],
  commercial: [
    'Devis pour un shooting produit e-commerce, 3h',
    'Devis mariage : photo + vidéo clip 5min',
    'Facture pour le dernier devis',
    'Devis community management Instagram — 1 mois',
  ],
  drive: [
    'Lance le classement des fichiers',
    'Synchronise les devis et factures sur Drive',
    'Classe les documents du dossier À_Classer',
  ],
  social: [
    'Programme un post Instagram pour demain à 10h',
    'Crée une caption pour une vidéo mariage',
    'Programme un post LinkedIn corporate',
  ],
}

interface ClientButton {
  id: string
  label: string
  sub: string
}

interface Message {
  id: number
  role: 'user' | 'agent'
  text: string
  agentKey?: AgentKey
  intent?: string
  data?: Record<string, unknown> | null
  loading?: boolean
  clientButtons?: ClientButton[]   // boutons de sélection client
  pendingMessage?: string          // message original en attente
  buttonsUsed?: boolean            // true après qu'un bouton a été cliqué
}

function renderMarkdown(text: string) {
  return text
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank" rel="noreferrer" class="underline text-blue-600">$1</a>')
    .replace(/\n/g, '<br/>')
}

function AgentBubble({ msg, agentCfg, onClientSelect }: {
  msg: Message
  agentCfg: typeof AGENTS[number]
  onClientSelect?: (clientName: string, pendingMessage: string, msgId: number) => void
}) {
  const Icon = agentCfg.Icon
  return (
    <div className="flex gap-3 items-start">
      <div className={clsx('w-8 h-8 rounded-full flex items-center justify-center shrink-0 mt-0.5', agentCfg.bg)}>
        <Icon size={15} className={agentCfg.color} />
      </div>
      <div className="flex-1 max-w-[75%]">
        <div className="flex items-center gap-2 mb-1">
          <span className={clsx('text-xs font-semibold', agentCfg.color)}>{agentCfg.label}</span>
          {msg.intent && msg.intent !== 'autre' && (
            <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">{msg.intent}</span>
          )}
        </div>
        {msg.loading ? (
          <div className="bg-white border border-gray-100 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm">
            <Loader2 size={16} className="animate-spin text-gray-400" />
          </div>
        ) : (
          <div
            className="bg-white border border-gray-100 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm text-sm text-gray-700 leading-relaxed"
            dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text) }}
          />
        )}
        {/* Boutons sélection client */}
        {msg.clientButtons && !msg.buttonsUsed && onClientSelect && (
          <div className="mt-2 flex flex-wrap gap-2">
            {msg.clientButtons.map(c => (
              <button
                key={c.id}
                onClick={() => onClientSelect(c.label, msg.pendingMessage ?? '', msg.id)}
                className="flex flex-col items-start px-3 py-2 bg-white border border-purple-200 hover:border-purple-400 hover:bg-purple-50 rounded-xl text-left transition-colors"
              >
                <span className="text-xs font-semibold text-gray-800">{c.label}</span>
                {c.sub && <span className="text-xs text-gray-400">{c.sub}</span>}
              </button>
            ))}
            <button
              onClick={() => onClientSelect('nouveau client', msg.pendingMessage ?? '', msg.id)}
              className="flex flex-col items-start px-3 py-2 bg-white border border-dashed border-gray-300 hover:border-gray-400 rounded-xl text-left transition-colors"
            >
              <span className="text-xs font-semibold text-gray-500">+ Nouveau client</span>
            </button>
          </div>
        )}
        {msg.buttonsUsed && msg.clientButtons && (
          <p className="mt-1 text-xs text-gray-400 italic">Client sélectionné ✓</p>
        )}
        {msg.data != null && !msg.data.action_required && (
          <div className="mt-2 bg-gray-50 border border-gray-100 rounded-xl px-4 py-3 text-xs space-y-1">
            {msg.data.quote_number != null && (
              <div className="flex justify-between">
                <span className="text-gray-400">Devis</span>
                <span className="font-mono font-semibold text-purple-700">{String(msg.data.quote_number)}</span>
              </div>
            )}
            {msg.data.invoice_number != null && (
              <div className="flex justify-between">
                <span className="text-gray-400">Facture</span>
                <span className="font-mono font-semibold text-green-700">{String(msg.data.invoice_number)}</span>
              </div>
            )}
            {msg.data.total_ttc != null && (
              <div className="flex justify-between">
                <span className="text-gray-400">Total TTC</span>
                <span className="font-bold text-gray-800">{Number(msg.data.total_ttc).toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })}</span>
              </div>
            )}
            {msg.data.due_date != null && (
              <div className="flex justify-between">
                <span className="text-gray-400">Échéance</span>
                <span className="text-gray-700">{String(msg.data.due_date)}</span>
              </div>
            )}
            {Array.isArray(msg.data.uploaded_quotes) && (msg.data.uploaded_quotes as Array<unknown>).length > 0 && (
              <div className="flex justify-between">
                <span className="text-gray-400">Devis uploadés</span>
                <span className="text-gray-700">{(msg.data.uploaded_quotes as Array<unknown>).length}</span>
              </div>
            )}
            {Array.isArray(msg.data.uploaded_invoices) && (msg.data.uploaded_invoices as Array<unknown>).length > 0 && (
              <div className="flex justify-between">
                <span className="text-gray-400">Factures uploadées</span>
                <span className="text-gray-700">{(msg.data.uploaded_invoices as Array<unknown>).length}</span>
              </div>
            )}
            {Array.isArray(msg.data.items) && (msg.data.items as Array<{ service: string; quantity: number; unit: string; total: number }>).map((item, i) => (
              <div key={i} className="flex justify-between text-gray-500">
                <span>{item.service} × {item.quantity} {item.unit}</span>
                <span>{item.total.toFixed(0)}€</span>
              </div>
            ))}
            {msg.data.drive_url != null && (
              <a href={String(msg.data.drive_url)} target="_blank" rel="noreferrer" className="block text-blue-500 underline truncate">
                Voir sur Drive
              </a>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex gap-3 items-start justify-end">
      <div className="max-w-[75%]">
        <div className="bg-kbh text-white rounded-2xl rounded-tr-sm px-4 py-3 text-sm leading-relaxed">
          {text}
        </div>
      </div>
      <div className="w-8 h-8 rounded-full bg-kbh/10 flex items-center justify-center shrink-0 mt-0.5">
        <User size={15} className="text-kbh" />
      </div>
    </div>
  )
}

function makeWelcome(agent: typeof AGENTS[number], id: number): Message {
  return { id, role: 'agent', agentKey: agent.key, text: agent.welcome }
}

export default function ChatPage() {
  const nextId = useRef(1)

  const [activeTab, setActiveTab] = useState<AgentKey>('orchestrator')
  const [conversations, setConversations] = useState<Record<AgentKey, Message[]>>(() => {
    const init = {} as Record<AgentKey, Message[]>
    for (const a of AGENTS) {
      init[a.key] = [makeWelcome(a, nextId.current++)]
    }
    return init
  })
  const [sessionIds, setSessionIds] = useState<Record<AgentKey, string | null>>({
    orchestrator: null, commercial: null, drive: null, social: null,
  })
  const [loading, setLoading] = useState(false)
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const activeCfg = AGENTS.find(a => a.key === activeTab)!
  const messages = conversations[activeTab]
  const suggestions = SUGGESTIONS[activeTab]

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [conversations, activeTab])

  const switchTab = (key: AgentKey) => {
    setActiveTab(key)
    setInput('')
    setTimeout(() => inputRef.current?.focus(), 50)
  }

  const clearConversation = () => {
    setConversations(prev => ({ ...prev, [activeTab]: [makeWelcome(activeCfg, nextId.current++)] }))
    setSessionIds(prev => ({ ...prev, [activeTab]: null }))
  }

  const handleClientSelect = (clientName: string, pendingMessage: string, msgId: number) => {
    // Mark buttons as used
    setConversations(prev => ({
      ...prev,
      [activeTab]: prev[activeTab].map(m =>
        m.id === msgId ? { ...m, buttonsUsed: true } : m
      ),
    }))
    // Send combined message
    const combined = clientName === 'nouveau client'
      ? `${pendingMessage} (nouveau client)`
      : `${pendingMessage} pour ${clientName}`
    send(combined)
  }

  const send = async (text?: string) => {
    const msg = (text ?? input).trim()
    if (!msg || loading) return
    setInput('')

    const userMsg: Message = { id: nextId.current++, role: 'user', text: msg }
    const loadingMsg: Message = { id: nextId.current++, role: 'agent', agentKey: activeTab, loading: true, text: '' }
    setConversations(prev => ({ ...prev, [activeTab]: [...prev[activeTab], userMsg, loadingMsg] }))
    setLoading(true)

    try {
      const body: Record<string, string | null> = {
        message: msg,
        discord_user: 'dashboard',
        session_id: sessionIds[activeTab],
      }
      if (activeCfg.hint) body.channel_hint = activeCfg.hint

      const res = await fetch(`${BASE}/api/agents/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const data = await res.json()

      if (data.session_id) {
        setSessionIds(prev => ({ ...prev, [activeTab]: data.session_id }))
      }

      const replyAgent = (data.agent ?? activeTab) as AgentKey
      const responseData = data.data as Record<string, unknown> | null | undefined
      const isClientSelect = responseData?.action_required === 'client_select'
      setConversations(prev => ({
        ...prev,
        [activeTab]: prev[activeTab].map(m =>
          m.id === loadingMsg.id
            ? {
                ...m,
                loading: false,
                text: data.reply ?? 'Réponse reçue.',
                agentKey: replyAgent,
                intent: data.intent,
                data: responseData ?? null,
                clientButtons: isClientSelect
                  ? (responseData?.clients as ClientButton[] | undefined)
                  : undefined,
                pendingMessage: isClientSelect
                  ? (responseData?.pending_message as string | undefined)
                  : undefined,
              }
            : m
        ),
      }))
    } catch {
      setConversations(prev => ({
        ...prev,
        [activeTab]: prev[activeTab].map(m =>
          m.id === loadingMsg.id
            ? { ...m, loading: false, text: 'Impossible de contacter le backend.', agentKey: activeTab }
            : m
        ),
      }))
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  const handleKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    <div className="flex flex-col h-screen max-h-screen">
      {/* Header */}
      <div className="px-8 py-5 border-b border-gray-100 shrink-0">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-gray-900">Chat agents IA</h1>
            <p className="text-gray-400 text-sm mt-0.5">Parle directement aux agents — chaque onglet conserve sa mémoire</p>
          </div>
          <button
            onClick={clearConversation}
            title="Effacer la conversation"
            className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600 px-3 py-1.5 rounded-lg hover:bg-gray-100 transition-colors"
          >
            <RotateCcw size={13} />
            Effacer
          </button>
        </div>

        {/* Onglets agents */}
        <div className="flex gap-1 mt-4">
          {AGENTS.map(agent => {
            const Icon = agent.Icon
            const isActive = activeTab === agent.key
            const msgCount = conversations[agent.key].length - 1 // -1 pour le message de bienvenue
            return (
              <button
                key={agent.key}
                onClick={() => switchTab(agent.key)}
                className={clsx(
                  'flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all',
                  isActive
                    ? clsx(agent.bg, agent.color, 'shadow-sm')
                    : 'text-gray-400 hover:text-gray-600 hover:bg-gray-50'
                )}
              >
                <Icon size={14} />
                {agent.label}
                {msgCount > 0 && (
                  <span className={clsx(
                    'text-xs px-1.5 py-0.5 rounded-full',
                    isActive ? 'bg-white/70 text-current' : 'bg-gray-100 text-gray-400'
                  )}>
                    {msgCount}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-8 py-6 space-y-5">
        {messages.map(msg =>
          msg.role === 'user'
            ? <UserBubble key={msg.id} text={msg.text} />
            : <AgentBubble key={msg.id} msg={msg} agentCfg={AGENTS.find(a => a.key === (msg.agentKey ?? activeTab)) ?? activeCfg} onClientSelect={handleClientSelect} />
        )}
        <div ref={bottomRef} />
      </div>

      {/* Suggestions */}
      {messages.length === 1 && (
        <div className="px-8 pb-4 flex flex-wrap gap-2">
          {suggestions.map(s => (
            <button
              key={s}
              onClick={() => send(s)}
              className="text-xs px-3 py-1.5 bg-gray-100 hover:bg-gray-200 text-gray-600 rounded-full transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="px-8 py-5 border-t border-gray-100 shrink-0">
        <div className="flex gap-3 items-end">
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
            placeholder={`Message à l'${activeCfg.label}… (Entrée pour envoyer)`}
            rows={1}
            className="flex-1 border border-gray-200 rounded-xl px-4 py-3 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-kbh/30 focus:border-kbh/50 transition-all"
            style={{ maxHeight: 120, overflow: 'auto' }}
            disabled={loading}
          />
          <button
            onClick={() => send()}
            disabled={loading || !input.trim()}
            className="w-10 h-10 rounded-xl bg-kbh hover:bg-kbh/90 text-white flex items-center justify-center disabled:opacity-40 transition-colors shrink-0"
          >
            {loading ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
          </button>
        </div>
        <p className="text-xs text-gray-300 mt-2">Shift+Entrée pour un saut de ligne</p>
      </div>
    </div>
  )
}
