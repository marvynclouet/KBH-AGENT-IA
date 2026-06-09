'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { LayoutDashboard, TrendingUp, Calendar, Settings, Bot, Cpu, MessageSquare } from 'lucide-react'
import clsx from 'clsx'

const nav = [
  { href: '/', label: 'Vue globale', icon: LayoutDashboard },
  { href: '/chat', label: 'Chat agents', icon: MessageSquare },
  { href: '/agents', label: 'Agents IA', icon: Cpu },
  { href: '/commercial', label: 'Commercial', icon: TrendingUp },
  { href: '/social', label: 'Social', icon: Calendar },
  { href: '/config', label: 'Configuration', icon: Settings },
]

export default function Sidebar() {
  const path = usePathname()

  return (
    <aside className="w-56 min-h-screen bg-kbh flex flex-col shrink-0">
      {/* Brand */}
      <div className="px-6 py-6 border-b border-kbh-light">
        <div className="flex items-center gap-2">
          <Bot size={20} className="text-white" />
          <span className="text-white font-black text-lg tracking-widest">KBH</span>
        </div>
        <p className="text-white/40 text-xs mt-0.5 tracking-wide">Agent System</p>
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4">
        {nav.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={clsx(
              'flex items-center gap-3 px-6 py-3 text-sm transition-colors',
              path === href
                ? 'bg-white/10 text-white font-semibold border-r-2 border-white'
                : 'text-white/60 hover:text-white hover:bg-white/5'
            )}
          >
            <Icon size={16} />
            {label}
          </Link>
        ))}
      </nav>

      {/* Footer */}
      <div className="px-6 py-4 border-t border-kbh-light">
        <p className="text-white/30 text-xs">KBH Agency · v1.0</p>
      </div>
    </aside>
  )
}
