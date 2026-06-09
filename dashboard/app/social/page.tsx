'use client'

import { useEffect, useState } from 'react'
import { api, ScheduledPost, Client } from '@/lib/api'
import {
  parseISO, format, startOfWeek, addDays, isSameDay, isAfter, startOfDay,
} from 'date-fns'
import { fr } from 'date-fns/locale'
import { ChevronLeft, ChevronRight, FolderSearch, Loader2 } from 'lucide-react'
import clsx from 'clsx'

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

const PLATFORM_COLOR: Record<string, string> = {
  instagram: 'bg-pink-100 text-pink-700 border-pink-200',
  tiktok: 'bg-gray-900 text-white border-gray-700',
  linkedin: 'bg-blue-100 text-blue-700 border-blue-200',
  facebook: 'bg-blue-50 text-blue-600 border-blue-100',
}

const PLATFORM_EMOJI: Record<string, string> = {
  instagram: '📷',
  tiktok: '🎵',
  linkedin: '💼',
  facebook: '👥',
}

const STATUS_DOT: Record<string, string> = {
  scheduled: 'bg-amber-400',
  published: 'bg-green-400',
  failed: 'bg-red-400',
  cancelled: 'bg-gray-300',
}

function WeekCalendar({ posts, weekStart }: { posts: ScheduledPost[]; weekStart: Date }) {
  const days = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i))

  return (
    <div className="grid grid-cols-7 gap-2">
      {/* Headers */}
      {days.map(day => (
        <div key={day.toISOString()} className="text-center">
          <p className="text-xs text-gray-400 uppercase tracking-wide mb-1">
            {format(day, 'EEE', { locale: fr })}
          </p>
          <p className={clsx(
            'text-sm font-semibold w-8 h-8 mx-auto rounded-full flex items-center justify-center',
            isSameDay(day, new Date()) ? 'bg-kbh text-white' : 'text-gray-700'
          )}>
            {format(day, 'd')}
          </p>
        </div>
      ))}

      {/* Posts per day */}
      {days.map(day => {
        const dayPosts = posts.filter(p => p.scheduled_at && isSameDay(parseISO(p.scheduled_at), day))
        return (
          <div key={day.toISOString()} className="min-h-24 space-y-1">
            {dayPosts.map(post => (
              <div
                key={post.id}
                className={clsx(
                  'text-xs p-1.5 rounded border cursor-default',
                  PLATFORM_COLOR[post.platform] ?? 'bg-gray-100 text-gray-600 border-gray-200'
                )}
                title={post.caption ?? ''}
              >
                <div className="flex items-center gap-1 mb-0.5">
                  <span className={`w-1.5 h-1.5 rounded-full ${STATUS_DOT[post.status] ?? 'bg-gray-300'}`} />
                  <span className="font-medium">
                    {post.scheduled_at ? format(parseISO(post.scheduled_at), 'HH:mm') : ''}
                  </span>
                  <span>{PLATFORM_EMOJI[post.platform] ?? '📱'}</span>
                </div>
                <p className="line-clamp-2 leading-tight opacity-80">{post.caption}</p>
              </div>
            ))}
          </div>
        )
      })}
    </div>
  )
}

type ScanResult = { processed: number; errors: number; results: { file: string; platform: string; scheduled_at: string; caption_preview: string }[]; message?: string }

export default function SocialPage() {
  const [posts, setPosts] = useState<ScheduledPost[]>([])
  const [clients, setClients] = useState<Client[]>([])
  const [loading, setLoading] = useState(true)
  const [weekStart, setWeekStart] = useState(startOfWeek(new Date(), { weekStartsOn: 1 }))
  const [filterPlatform, setFilterPlatform] = useState('')
  const [scanning, setScanning] = useState(false)
  const [scanResult, setScanResult] = useState<ScanResult | null>(null)

  useEffect(() => {
    Promise.all([api.posts.list(), api.clients.list()])
      .then(([p, c]) => { setPosts(p); setClients(c) })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  const handleScanDrive = async () => {
    setScanning(true)
    setScanResult(null)
    try {
      const res = await fetch(`${BASE}/api/agents/social/scan-drive`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ client_name: 'KBH' }),
      })
      const data: ScanResult = await res.json()
      setScanResult(data)
      if (data.processed > 0) {
        const updated = await api.posts.list()
        setPosts(updated)
      }
    } catch (e) {
      setScanResult({ processed: 0, errors: 1, results: [], message: String(e) })
    } finally {
      setScanning(false)
    }
  }

  const platforms = Array.from(new Set(posts.map(p => p.platform)))
  const filtered = filterPlatform ? posts.filter(p => p.platform === filterPlatform) : posts
  const upcomingCount = posts.filter(p => p.status === 'scheduled' && p.scheduled_at && isAfter(parseISO(p.scheduled_at), startOfDay(new Date()))).length

  if (loading) return <div className="flex items-center justify-center h-64 text-gray-400 animate-pulse">Chargement…</div>

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Agent Social</h1>
          <p className="text-gray-500 text-sm mt-1">Calendrier éditorial — {upcomingCount} post(s) à venir</p>
        </div>
        <button
          onClick={handleScanDrive}
          disabled={scanning}
          className="flex items-center gap-2 px-4 py-2 bg-[#1A1A2E] text-white text-sm rounded-lg hover:bg-[#2a2a4e] transition-colors disabled:opacity-50"
        >
          {scanning ? <Loader2 size={15} className="animate-spin" /> : <FolderSearch size={15} />}
          {scanning ? 'Scan en cours…' : 'Scanner Drive (À_Poster)'}
        </button>
      </div>

      {/* Résultat du scan */}
      {scanResult && (
        <div className={clsx(
          'mb-6 p-4 rounded-xl border text-sm',
          scanResult.errors > 0 && scanResult.processed === 0
            ? 'bg-red-50 border-red-200 text-red-700'
            : 'bg-green-50 border-green-200 text-green-700'
        )}>
          {scanResult.message ? (
            <p>{scanResult.message}</p>
          ) : (
            <>
              <p className="font-semibold mb-2">
                {scanResult.processed} vidéo(s) programmée(s)
                {scanResult.errors > 0 ? ` · ${scanResult.errors} erreur(s)` : ''}
              </p>
              {scanResult.results.map((r, i) => (
                <div key={i} className="text-xs opacity-80 mb-1">
                  <span className="font-medium">{r.file}</span> → {r.platform}
                  {r.scheduled_at && ` · ${new Date(r.scheduled_at).toLocaleString('fr-FR')}`}
                  {r.caption_preview && <span className="block ml-2 italic">{r.caption_preview}…</span>}
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {/* Filtres */}
      <div className="flex items-center justify-end mb-6">
        <div className="flex gap-2">
          <button
            onClick={() => setFilterPlatform('')}
            className={clsx('text-xs px-3 py-1.5 rounded-full border transition-colors',
              filterPlatform === '' ? 'bg-kbh text-white border-kbh' : 'border-gray-200 text-gray-600 hover:border-kbh'
            )}
          >
            Toutes
          </button>
          {platforms.map(p => (
            <button
              key={p}
              onClick={() => setFilterPlatform(p === filterPlatform ? '' : p)}
              className={clsx('text-xs px-3 py-1.5 rounded-full border transition-colors',
                filterPlatform === p ? 'bg-kbh text-white border-kbh' : 'border-gray-200 text-gray-600 hover:border-kbh'
              )}
            >
              {PLATFORM_EMOJI[p]} {p}
            </button>
          ))}
        </div>
      </div>

      {/* Calendar navigation */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-6 mb-6">
        <div className="flex items-center justify-between mb-6">
          <h2 className="font-semibold text-gray-700">
            Semaine du {format(weekStart, 'd MMMM yyyy', { locale: fr })}
          </h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setWeekStart(d => addDays(d, -7))}
              className="p-1.5 rounded-lg hover:bg-gray-100 transition-colors text-gray-500"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              onClick={() => setWeekStart(startOfWeek(new Date(), { weekStartsOn: 1 }))}
              className="text-xs px-3 py-1 rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 transition-colors"
            >
              Aujourd'hui
            </button>
            <button
              onClick={() => setWeekStart(d => addDays(d, 7))}
              className="p-1.5 rounded-lg hover:bg-gray-100 transition-colors text-gray-500"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>

        <WeekCalendar posts={filtered} weekStart={weekStart} />
      </div>

      {/* Liste des posts à venir */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm">
        <div className="px-6 py-4 border-b border-gray-50">
          <h2 className="font-semibold text-gray-700">Posts programmés</h2>
        </div>
        <div className="divide-y divide-gray-50 max-h-96 overflow-y-auto">
          {filtered.length === 0 && (
            <p className="px-6 py-8 text-sm text-gray-400 text-center">Aucun post programmé</p>
          )}
          {filtered
            .sort((a, b) => (a.scheduled_at > b.scheduled_at ? 1 : -1))
            .map(post => (
              <div key={post.id} className="flex items-start gap-4 px-6 py-3">
                <div className="shrink-0 mt-0.5">
                  <span className="text-lg">{PLATFORM_EMOJI[post.platform] ?? '📱'}</span>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className={clsx('text-xs px-2 py-0.5 rounded-full border', PLATFORM_COLOR[post.platform] ?? 'bg-gray-100 text-gray-600 border-gray-200')}>
                      {post.platform}
                    </span>
                    <span className={`w-1.5 h-1.5 rounded-full ${STATUS_DOT[post.status] ?? 'bg-gray-300'}`} />
                    <span className="text-xs text-gray-400">{post.status}</span>
                    {post.metricool_post_id && (
                      <span className="text-xs text-gray-300">Metricool ✓</span>
                    )}
                  </div>
                  <p className="text-sm text-gray-700 line-clamp-2">{post.caption}</p>
                  {post.hashtags && (
                    <p className="text-xs text-gray-400 mt-0.5 truncate">{post.hashtags}</p>
                  )}
                </div>
                <div className="text-right shrink-0">
                  <p className="text-xs font-medium text-gray-600">
                    {post.scheduled_at ? format(parseISO(post.scheduled_at), 'dd/MM', { locale: fr }) : ''}
                  </p>
                  <p className="text-xs text-gray-400">
                    {post.scheduled_at ? format(parseISO(post.scheduled_at), 'HH:mm') : ''}
                  </p>
                </div>
              </div>
            ))}
        </div>
      </div>
    </div>
  )
}
