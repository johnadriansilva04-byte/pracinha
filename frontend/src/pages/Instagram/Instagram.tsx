import { useState, useEffect } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import { useIntegrationStatus } from '../../hooks/useIntegrationStatus'
import { TrendingUp, Heart, MessageSquare, Eye } from 'lucide-react'

interface Content {
  id: string
  instagram_id: string
  content_type: 'POST' | 'REEL' | 'STORY'
  media_url: string
  caption: string
  timestamp: string
  likes_count: number
  comments_count: number
  shares_count: number
  saves_count: number
  impressions: number
  reach: number
  engagement_rate: number
  permalink: string
}

export default function Instagram() {
  const { status } = useIntegrationStatus('instagram')
  const [content, setContent] = useState<Content[]>([])
  const [loading, setLoading] = useState(true)
  const [periodFilter, setPeriodFilter] = useState('7d')

  useEffect(() => {
    loadContent()
  }, [periodFilter])

  const loadContent = async () => {
    try {
      setLoading(true)
      // API call to load content
      // const response = await fetch(`/api/instagram/content?period=${periodFilter}&type=${typeFilter}`)
      // const data = await response.json()
      // setContent(data.data || [])
      setContent([])
    } catch (error) {
      console.error('Error loading content:', error)
    } finally {
      setLoading(false)
    }
  }

  const formatNumber = (num: number) => {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M'
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K'
    return num.toString()
  }

  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    return date.toLocaleDateString('pt-BR')
  }

  const getContentTypeIcon = (type: string) => {
    switch (type) {
      case 'REEL':
        return '🎬'
      case 'STORY':
        return '📖'
      default:
        return '📷'
    }
  }

  const sortedContent = [...content].sort((a, b) => b.engagement_rate - a.engagement_rate)
  const topReels = content.filter(c => c.content_type === 'REEL').sort((a, b) => b.engagement_rate - a.engagement_rate).slice(0, 5)
  const topPosts = content.filter(c => c.content_type === 'POST').sort((a, b) => b.engagement_rate - a.engagement_rate).slice(0, 5)
  const topStories = content.filter(c => c.content_type === 'STORY').sort((a, b) => b.engagement_rate - a.engagement_rate).slice(0, 5)

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Conteúdo"
        title="Análise de Conteúdo"
        description="Desempenho e ranking dos seus conteúdos do Instagram."
        right={
          <StatusBadge tone={status === 'online' ? 'green' : 'red'}>
            {status === 'online' ? '🟢 ONLINE' : '🔴 OFFLINE'}
          </StatusBadge>
        }
      />

      {/* Filtros de Período */}
      <Panel className="rounded-2xl">
        <div className="flex gap-2 flex-wrap">
          <button
            onClick={() => setPeriodFilter('7d')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              periodFilter === '7d' ? 'bg-pink-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Últimos 7 dias
          </button>
          <button
            onClick={() => setPeriodFilter('30d')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              periodFilter === '30d' ? 'bg-pink-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Últimos 30 dias
          </button>
          <button
            onClick={() => setPeriodFilter('90d')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              periodFilter === '90d' ? 'bg-pink-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Últimos 90 dias
          </button>
          <button
            onClick={() => setPeriodFilter('all')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              periodFilter === 'all' ? 'bg-pink-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Todos
          </button>
        </div>
      </Panel>

      {/* Ranking de Conteúdo */}
      <Panel title="Melhores Conteúdos" className="rounded-2xl">
        {loading ? (
          <div className="text-center py-12">
            <p className="text-dark-400">Carregando conteúdo...</p>
          </div>
        ) : sortedContent.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-dark-400">Nenhum conteúdo ainda.</p>
            <p className="text-xs text-dark-500 mt-1">Os dados aparecerão após a sincronização.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {sortedContent.slice(0, 10).map((item, index) => (
              <div key={item.id} className="p-4 rounded-lg border border-dark-800 bg-dark-800/50 hover:border-dark-700 transition-all">
                <div className="flex items-start gap-4">
                  <div className="text-2xl font-bold text-pink-500 w-8">
                    #{index + 1}
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-lg">{getContentTypeIcon(item.content_type)}</span>
                      <span className="text-xs font-medium text-dark-400">{item.content_type}</span>
                      <span className="text-xs text-dark-500">•</span>
                      <span className="text-xs text-dark-500">{formatDate(item.timestamp)}</span>
                    </div>
                    
                    {item.caption && (
                      <p className="text-sm text-dark-200 mb-3 line-clamp-2">{item.caption}</p>
                    )}
                    
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                      <div className="flex items-center gap-2">
                        <Heart className="w-4 h-4 text-red-400" />
                        <div>
                          <p className="text-sm font-semibold text-dark-50">{formatNumber(item.likes_count)}</p>
                          <p className="text-xs text-dark-500">Curtidas</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <MessageSquare className="w-4 h-4 text-blue-400" />
                        <div>
                          <p className="text-sm font-semibold text-dark-50">{formatNumber(item.comments_count)}</p>
                          <p className="text-xs text-dark-500">Comentários</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Eye className="w-4 h-4 text-green-400" />
                        <div>
                          <p className="text-sm font-semibold text-dark-50">{formatNumber(item.reach || 0)}</p>
                          <p className="text-xs text-dark-500">Alcance</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <TrendingUp className="w-4 h-4 text-purple-400" />
                        <div>
                          <p className="text-sm font-semibold text-dark-50">{item.engagement_rate.toFixed(2)}%</p>
                          <p className="text-xs text-dark-500">Engajamento</p>
                        </div>
                      </div>
                    </div>
                  </div>
                  
                  {item.permalink && (
                    <a
                      href={item.permalink}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-ghost text-xs"
                    >
                      Ver no Instagram
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* Filtros por Tipo */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Panel title="Top Reels" className="rounded-2xl">
          {topReels.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-sm text-dark-400">Sem dados</p>
            </div>
          ) : (
            <div className="space-y-3">
              {topReels.map((item, index) => (
                <div key={item.id} className="flex items-center gap-3 p-2 rounded-lg bg-dark-800/30">
                  <span className="text-lg font-bold text-pink-500">#{index + 1}</span>
                  <div className="flex-1">
                    <p className="text-xs text-dark-400">{formatDate(item.timestamp)}</p>
                    <p className="text-sm font-semibold text-dark-50">{item.engagement_rate.toFixed(2)}% engajamento</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel title="Top Posts" className="rounded-2xl">
          {topPosts.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-sm text-dark-400">Sem dados</p>
            </div>
          ) : (
            <div className="space-y-3">
              {topPosts.map((item, index) => (
                <div key={item.id} className="flex items-center gap-3 p-2 rounded-lg bg-dark-800/30">
                  <span className="text-lg font-bold text-pink-500">#{index + 1}</span>
                  <div className="flex-1">
                    <p className="text-xs text-dark-400">{formatDate(item.timestamp)}</p>
                    <p className="text-sm font-semibold text-dark-50">{item.engagement_rate.toFixed(2)}% engajamento</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel title="Top Stories" className="rounded-2xl">
          {topStories.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-sm text-dark-400">Sem dados</p>
            </div>
          ) : (
            <div className="space-y-3">
              {topStories.map((item, index) => (
                <div key={item.id} className="flex items-center gap-3 p-2 rounded-lg bg-dark-800/30">
                  <span className="text-lg font-bold text-pink-500">#{index + 1}</span>
                  <div className="flex-1">
                    <p className="text-xs text-dark-400">{formatDate(item.timestamp)}</p>
                    <p className="text-sm font-semibold text-dark-50">{item.engagement_rate.toFixed(2)}% engajamento</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  )
}