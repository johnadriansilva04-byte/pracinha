import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, TrendingUp, AlertCircle, MessageSquare, Users, RefreshCw } from 'lucide-react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import Stat from '../../components/ui/Stat'
import { useIntegrationStatus } from '../../hooks/useIntegrationStatus'

interface Diagnostic {
  metric_name: string
  interpretation: string
  recommendation: string
  change_percent: number
}

export default function Dashboard() {
  const { status: instaStatus } = useIntegrationStatus('instagram')
  const [diagnostics, setDiagnostics] = useState<Diagnostic[]>([])
  const [loadingDiagnostics, setLoadingDiagnostics] = useState(false)
  const [alerts, setAlerts] = useState<any[]>([])
  const [loadingAlerts, setLoadingAlerts] = useState(false)
  const [kpis] = useState({
    followers: 0,
    reach: 0,
    engagement: 0,
    views: 0,
    leads: 0
  })

  useEffect(() => {
    if (instaStatus === 'online') {
      loadDiagnostics()
      loadKPIs()
      loadAlerts()
    }
  }, [instaStatus])

  const loadDiagnostics = async () => {
    try {
      setLoadingDiagnostics(true)
      // API call to load diagnostics
      // const response = await fetch('/api/instagram/diagnostics?days=7')
      // const data = await response.json()
      // setDiagnostics(data.data || [])
      setDiagnostics([])
    } catch (error) {
      console.error('Error loading diagnostics:', error)
    } finally {
      setLoadingDiagnostics(false)
    }
  }

  const loadKPIs = async () => {
    try {
      // API call to load KPIs
      // const response = await fetch('/api/instagram/metrics')
      // const data = await response.json()
      // setKpis({
      //   followers: data.data.followers || 0,
      //   reach: data.data.reach || 0,
      //   engagement: data.data.engagement_rate || 0,
      //   views: data.data.impressions || 0,
      //   leads: 0 // Would come from leads endpoint
      // })
    } catch (error) {
      console.error('Error loading KPIs:', error)
    }
  }

  const loadAlerts = async () => {
    try {
      setLoadingAlerts(true)
      // API call to load alerts
      // const response = await fetch('/api/instagram/alerts?unread_only=true&limit=5')
      // const data = await response.json()
      // setAlerts(data.data || [])
      setAlerts([])
    } catch (error) {
      console.error('Error loading alerts:', error)
    } finally {
      setLoadingAlerts(false)
    }
  }

  const handleGenerateDiagnostics = async () => {
    try {
      setLoadingDiagnostics(true)
      // API call to generate diagnostics
      // await fetch('/api/instagram/diagnostics/generate', { method: 'POST' })
      await loadDiagnostics()
    } catch (error) {
      console.error('Error generating diagnostics:', error)
    } finally {
      setLoadingDiagnostics(false)
    }
  }

  const formatNumber = (num: number) => {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M'
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K'
    return num.toString()
  }

  const getChangeIndicator = (changePercent: number) => {
    if (changePercent > 0) return `↑ ${changePercent.toFixed(1)}%`
    if (changePercent < 0) return `↓ ${Math.abs(changePercent).toFixed(1)}%`
    return '0%'
  }

  const getChangeColor = (changePercent: number) => {
    if (changePercent > 0) return 'text-green-400'
    if (changePercent < 0) return 'text-red-400'
    return 'text-dark-400'
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Dashboard"
        title="Instagram Command Center"
        description="Visão geral da operação do Instagram."
        right={
          <StatusBadge tone={instaStatus === 'online' ? 'green' : 'red'}>
            {instaStatus === 'online' ? '🟢 ONLINE' : '🔴 OFFLINE'}
          </StatusBadge>
        }
      />

      {/* Status da Conexão */}
      {instaStatus !== 'online' && (
        <Panel className="rounded-2xl border-red-500/30 bg-red-500/10">
          <div className="flex items-center gap-3">
            <AlertCircle className="w-5 h-5 text-red-400" />
            <div>
              <h3 className="text-sm font-semibold text-red-400">Instagram desconectado</h3>
              <p className="text-xs text-red-300/70">Vá em Configurações para reconectar sua conta.</p>
            </div>
            <Link to="/settings" className="ml-auto btn-primary text-xs">
              Reconectar
            </Link>
          </div>
        </Panel>
      )}

      {/* KPIs Principais */}
      <Panel title="KPIs Principais" className="rounded-2xl">
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <Stat label="Seguidores" value={formatNumber(kpis.followers)} tone="instagram" sub="total" />
          <Stat label="Alcance" value={formatNumber(kpis.reach)} tone="instagram" sub="pessoas" />
          <Stat label="Engajamento" value={`${kpis.engagement.toFixed(1)}%`} tone="instagram" sub="taxa" />
          <Stat label="Visualizações" value={formatNumber(kpis.views)} tone="instagram" sub="total" />
          <Stat label="Leads" value={kpis.leads.toString()} tone="instagram" sub="novos" />
        </div>
      </Panel>

      {/* Diagnóstico Automático */}
      <Panel title="Diagnóstico Automático" className="rounded-2xl">
        <div className="flex items-center justify-between mb-4">
          <p className="text-xs text-dark-500">Análise baseada nos últimos 7 dias</p>
          {instaStatus === 'online' && (
            <button
              onClick={handleGenerateDiagnostics}
              disabled={loadingDiagnostics}
              className="btn-ghost text-xs"
            >
              <RefreshCw className={`w-4 h-4 ${loadingDiagnostics ? 'animate-spin' : ''}`} />
            </button>
          )}
        </div>
        
        {loadingDiagnostics ? (
          <div className="text-center py-8">
            <p className="text-dark-400">Gerando diagnóstico...</p>
          </div>
        ) : diagnostics.length === 0 ? (
          <div className="space-y-3">
            <div className="flex items-start gap-3 p-3 rounded-lg bg-dark-800/50">
              <TrendingUp className="w-4 h-4 text-green-400 mt-0.5" />
              <div>
                <p className="text-sm text-dark-200">Aguardando dados para análise</p>
                <p className="text-xs text-dark-500">Conecte sua conta do Instagram para começar.</p>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {diagnostics.slice(0, 5).map((diagnostic, index) => (
              <div key={index} className="flex items-start gap-3 p-3 rounded-lg bg-dark-800/50">
                <TrendingUp className={`w-4 h-4 mt-0.5 ${getChangeColor(diagnostic.change_percent)}`} />
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <p className="text-sm font-medium text-dark-200">{diagnostic.metric_name}</p>
                    <span className={`text-xs ${getChangeColor(diagnostic.change_percent)}`}>
                      {getChangeIndicator(diagnostic.change_percent)}
                    </span>
                  </div>
                  <p className="text-xs text-dark-300 mb-1">{diagnostic.interpretation}</p>
                  <p className="text-xs text-dark-500">{diagnostic.recommendation}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* Melhores Conteúdos */}
      <Panel title="Melhores Conteúdos" className="rounded-2xl">
        <div className="text-center py-8">
          <p className="text-sm text-dark-400">Nenhum conteúdo ainda.</p>
          <p className="text-xs text-dark-500 mt-1">Os dados aparecerão após a sincronização.</p>
        </div>
      </Panel>

      {/* Atendimento Pendente */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Panel title="Comentários Pendentes" className="rounded-2xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <MessageSquare className="w-5 h-5 text-dark-400" />
              <div>
                <p className="text-2xl font-bold text-dark-50">0</p>
                <p className="text-xs text-dark-500">comentários sem resposta</p>
              </div>
            </div>
            <Link to="/comments" className="btn-ghost text-xs">
              Ver todos <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </Panel>

        <Panel title="Direct Pendente" className="rounded-2xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Users className="w-5 h-5 text-dark-400" />
              <div>
                <p className="text-2xl font-bold text-dark-50">0</p>
                <p className="text-xs text-dark-500">conversas aguardando</p>
              </div>
            </div>
            <Link to="/direct" className="btn-ghost text-xs">
              Ver todos <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </Panel>
      </div>

      {/* Alertas */}
      <Panel title="Alertas" className="rounded-2xl">
        {loadingAlerts ? (
          <div className="text-center py-8">
            <p className="text-dark-400">Carregando alertas...</p>
          </div>
        ) : alerts.length === 0 ? (
          <div className="text-center py-8">
            <p className="text-sm text-dark-400">Nenhum alerta.</p>
            <p className="text-xs text-dark-500 mt-1">Você será notificado sobre eventos importantes.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {alerts.slice(0, 5).map((alert) => (
              <div key={alert.id} className="flex items-start gap-3 p-3 rounded-lg bg-dark-800/50">
                <div className={`w-2 h-2 rounded-full mt-2 ${
                  alert.severity === 'critical' ? 'bg-red-500' :
                  alert.severity === 'error' ? 'bg-red-400' :
                  alert.severity === 'warning' ? 'bg-yellow-400' :
                  'bg-blue-400'
                }`} />
                <div className="flex-1">
                  <p className="text-sm font-medium text-dark-200">{alert.title}</p>
                  <p className="text-xs text-dark-400 mt-1">{alert.message}</p>
                  <p className="text-xs text-dark-500 mt-1">{new Date(alert.created_at).toLocaleString('pt-BR')}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  )
}