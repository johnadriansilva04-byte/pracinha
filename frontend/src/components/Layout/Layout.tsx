import { Outlet, Link } from 'react-router-dom'
import { Instagram, MessageSquare, Users, Bot, Settings, LayoutDashboard, FileText } from 'lucide-react'

export default function Layout() {
  return (
    <div className="min-h-screen bg-dark-950">
      <aside className="fixed left-0 top-0 h-full w-64 bg-dark-900 border-r border-dark-800 flex flex-col">
        <div className="p-6 border-b border-dark-800">
          <div className="flex items-center gap-3">
            <Instagram className="w-8 h-8 text-pink-500" />
            <div>
              <h1 className="text-xl font-bold text-dark-50">Instagram Command</h1>
              <p className="text-xs text-dark-500 mt-1">Central de operações</p>
            </div>
          </div>
        </div>
        <nav className="flex-1 p-4 space-y-2 overflow-y-auto">
          
          <Link
            to="/"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-semibold bg-pink-600 text-white hover:bg-pink-700 transition-colors"
          >
            <LayoutDashboard className="w-5 h-5" />
            Dashboard
          </Link>

          <Link
            to="/instagram"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <FileText className="w-5 h-5" />
            Conteúdo
          </Link>

          <Link
            to="/comments"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <MessageSquare className="w-5 h-5" />
            Comentários
          </Link>

          <Link
            to="/direct"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <MessageSquare className="w-5 h-5" />
            Direct
          </Link>

          <Link
            to="/leads"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <Users className="w-5 h-5" />
            Leads
          </Link>

          <Link
            to="/automation"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <Bot className="w-5 h-5" />
            Automação
          </Link>

          <Link
            to="/settings"
            className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-dark-300 hover:bg-dark-800 hover:text-dark-50 transition-colors"
          >
            <Settings className="w-5 h-5" />
            Configurações
          </Link>

        </nav>
      </aside>
      <main className="ml-64 p-6">
        <Outlet />
      </main>
    </div>
  )
}
