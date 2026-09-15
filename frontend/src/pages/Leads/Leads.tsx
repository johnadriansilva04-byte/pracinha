import { useState, useEffect } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import { Users, TrendingUp, MessageSquare, Phone, CheckCircle, XCircle } from 'lucide-react'

interface Lead {
  id: string
  username: string
  instagram_user_id: string
  source_type: 'comment' | 'direct'
  source_id?: string
  interest_topic?: string
  status: 'new' | 'conversing' | 'interested' | 'sent_whatsapp' | 'converted' | 'lost'
  qualification_score: number
  notes?: string
  sent_to_whatsapp_at?: string
  converted_at?: string
  created_at: string
}

export default function Leads() {
  const [leads, setLeads] = useState<Lead[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<string>('all')
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null)

  useEffect(() => {
    loadLeads()
  }, [])

  const loadLeads = async () => {
    try {
      setLoading(true)
      // API call to load leads
      // const response = await fetch('/api/instagram/leads')
      // const data = await response.json()
      // setLeads(data.data || [])
      setLeads([])
    } catch (error) {
      console.error('Error loading leads:', error)
    } finally {
      setLoading(false)
    }
  }

  const updateLeadStatus = async (leadId: string, newStatus: string) => {
    try {
      // API call to update lead status
      // await fetch(`/api/instagram/leads/${leadId}/status`, {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ status: newStatus })
      // })
      
      setLeads(prev => prev.map(lead => 
        lead.id === leadId 
          ? { ...lead, status: newStatus as any }
          : lead
      ))
    } catch (error) {
      console.error('Error updating lead status:', error)
    }
  }

  const sendToWhatsApp = async (lead: Lead) => {
    try {
      // API call to send to WhatsApp
      // await fetch(`/api/instagram/leads/${lead.id}/send-whatsapp`, {
      //   method: 'POST'
      // })
      
      setLeads(prev => prev.map(l => 
        l.id === lead.id 
          ? { 
              ...l, 
              status: 'sent_whatsapp',
              sent_to_whatsapp_at: new Date().toISOString()
            }
          : l
      ))
    } catch (error) {
      console.error('Error sending to WhatsApp:', error)
    }
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'new':
        return <StatusBadge tone="blue">Novo</StatusBadge>
      case 'conversing':
        return <StatusBadge tone="yellow">Conversando</StatusBadge>
      case 'interested':
        return <StatusBadge tone="violet">Interessado</StatusBadge>
      case 'sent_whatsapp':
        return <StatusBadge tone="green">Enviado WhatsApp</StatusBadge>
      case 'converted':
        return <StatusBadge tone="green">Convertido</StatusBadge>
      case 'lost':
        return <StatusBadge tone="red">Perdido</StatusBadge>
      default:
        return <StatusBadge tone="slate">{status}</StatusBadge>
    }
  }

  const formatDate = (dateString?: string) => {
    if (!dateString) return '-'
    const date = new Date(dateString)
    return date.toLocaleDateString('pt-BR')
  }

  // Funnel metrics
  const funnelMetrics = {
    total: leads.length,
    new: leads.filter(l => l.status === 'new').length,
    conversing: leads.filter(l => l.status === 'conversing').length,
    interested: leads.filter(l => l.status === 'interested').length,
    sent_whatsapp: leads.filter(l => l.status === 'sent_whatsapp').length,
    converted: leads.filter(l => l.status === 'converted').length,
    lost: leads.filter(l => l.status === 'lost').length
  }

  const filteredLeads = filter === 'all' 
    ? leads 
    : leads.filter(lead => lead.status === filter)

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Leads"
        title="Gestão de Leads"
        description="Acompanhe e gerencie leads gerados pelo Instagram."
      />

      {/* Funnel Visualization */}
      <Panel title="Funil de Conversão" className="rounded-2xl">
        <div className="flex items-center justify-between gap-2 overflow-x-auto pb-4">
          {[
            { label: 'Interação', value: funnelMetrics.total, icon: MessageSquare, color: 'blue' },
            { label: 'Conversando', value: funnelMetrics.conversing, icon: MessageSquare, color: 'yellow' },
            { label: 'Interessado', value: funnelMetrics.interested, icon: TrendingUp, color: 'purple' },
            { label: 'WhatsApp', value: funnelMetrics.sent_whatsapp, icon: Phone, color: 'green' },
            { label: 'Convertido', value: funnelMetrics.converted, icon: CheckCircle, color: 'green' }
          ].map((step, index) => (
            <div key={step.label} className="flex items-center gap-2 min-w-[120px]">
              <div className={`flex-1 p-4 rounded-lg bg-${step.color}-500/20 border border-${step.color}-500/30`}>
                <div className="flex items-center gap-2 mb-2">
                  <step.icon className={`w-4 h-4 text-${step.color}-400`} />
                  <p className="text-xs font-semibold text-dark-300">{step.label}</p>
                </div>
                <p className="text-2xl font-bold text-dark-50">{step.value}</p>
              </div>
              {index < 4 && (
                <div className="text-dark-600">→</div>
              )}
            </div>
          ))}
        </div>
      </Panel>

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Users className="w-5 h-5 text-dark-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{funnelMetrics.total}</p>
              <p className="text-xs text-dark-500">Total Leads</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <TrendingUp className="w-5 h-5 text-green-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{funnelMetrics.converted}</p>
              <p className="text-xs text-dark-500">Convertidos</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Phone className="w-5 h-5 text-blue-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{funnelMetrics.sent_whatsapp}</p>
              <p className="text-xs text-dark-500">Enviados WhatsApp</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <XCircle className="w-5 h-5 text-red-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{funnelMetrics.lost}</p>
              <p className="text-xs text-dark-500">Perdidos</p>
            </div>
          </div>
        </div>
      </div>

      {/* Leads List */}
      <Panel title="Lista de Leads" className="rounded-2xl">
        {/* Filters */}
        <div className="flex gap-2 mb-4 flex-wrap">
          <button
            onClick={() => setFilter('all')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'all' ? 'bg-pink-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Todos
          </button>
          <button
            onClick={() => setFilter('new')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'new' ? 'bg-blue-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Novos
          </button>
          <button
            onClick={() => setFilter('conversing')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'conversing' ? 'bg-yellow-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Conversando
          </button>
          <button
            onClick={() => setFilter('interested')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'interested' ? 'bg-purple-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Interessados
          </button>
          <button
            onClick={() => setFilter('sent_whatsapp')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'sent_whatsapp' ? 'bg-green-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            WhatsApp
          </button>
          <button
            onClick={() => setFilter('converted')}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${
              filter === 'converted' ? 'bg-green-600 text-white' : 'text-dark-300 hover:bg-dark-800'
            }`}
          >
            Convertidos
          </button>
        </div>

        {loading ? (
          <div className="text-center py-12">
            <p className="text-dark-400">Carregando leads...</p>
          </div>
        ) : filteredLeads.length === 0 ? (
          <div className="text-center py-12">
            <Users className="w-12 h-12 text-dark-600 mx-auto mb-4" />
            <p className="text-dark-400">Nenhum lead encontrado.</p>
            <p className="text-xs text-dark-500 mt-1">Os leads aparecerão após interações no Instagram.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {filteredLeads.map((lead) => (
              <div
                key={lead.id}
                className="p-4 rounded-lg border border-dark-800 bg-dark-800/50 hover:border-dark-700 transition-all"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <div className="w-10 h-10 rounded-full bg-gradient-to-br from-pink-500 to-purple-500 flex items-center justify-center text-white font-bold">
                        {lead.username[0]?.toUpperCase()}
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-dark-50">@{lead.username}</p>
                        <div className="flex items-center gap-2 mt-1">
                          {getStatusBadge(lead.status)}
                          <span className="text-xs text-dark-500">
                            {lead.source_type === 'comment' ? 'Comentário' : 'Direct'}
                          </span>
                        </div>
                      </div>
                    </div>
                    
                    {lead.interest_topic && (
                      <p className="text-sm text-dark-300 mb-2">
                        <span className="text-dark-500">Interesse:</span> {lead.interest_topic}
                      </p>
                    )}
                    
                    <div className="flex gap-4 text-xs text-dark-500">
                      <span>Criado: {formatDate(lead.created_at)}</span>
                      {lead.sent_to_whatsapp_at && (
                        <span>WhatsApp: {formatDate(lead.sent_to_whatsapp_at)}</span>
                      )}
                      {lead.converted_at && (
                        <span>Convertido: {formatDate(lead.converted_at)}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-col gap-2">
                    {lead.status === 'new' || lead.status === 'conversing' ? (
                      <>
                        <button
                          onClick={() => updateLeadStatus(lead.id, 'interested')}
                          className="btn-ghost text-xs"
                        >
                          <TrendingUp className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => sendToWhatsApp(lead)}
                          className="btn-ghost text-xs"
                        >
                          <Phone className="w-4 h-4" />
                        </button>
                      </>
                    ) : lead.status === 'interested' ? (
                      <button
                        onClick={() => sendToWhatsApp(lead)}
                        className="btn-primary text-xs"
                      >
                        <Phone className="w-4 h-4" />
                      </button>
                    ) : lead.status === 'sent_whatsapp' ? (
                      <button
                        onClick={() => updateLeadStatus(lead.id, 'converted')}
                        className="btn-primary text-xs"
                      >
                        <CheckCircle className="w-4 h-4" />
                      </button>
                    ) : null}
                    
                    <button
                      onClick={() => setSelectedLead(lead)}
                      className="btn-ghost text-xs"
                    >
                      Detalhes
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* Lead Details Modal */}
      {selectedLead && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-dark-900 rounded-2xl p-6 max-w-md w-full">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-dark-50">Detalhes do Lead</h3>
              <button
                onClick={() => setSelectedLead(null)}
                className="text-dark-400 hover:text-dark-50"
              >
                ✕
              </button>
            </div>
            
            <div className="space-y-4">
              <div>
                <p className="text-xs text-dark-500 mb-1">Usuário</p>
                <p className="text-sm text-dark-200">@{selectedLead.username}</p>
              </div>
              
              <div>
                <p className="text-xs text-dark-500 mb-1">Status</p>
                {getStatusBadge(selectedLead.status)}
              </div>
              
              <div>
                <p className="text-xs text-dark-500 mb-1">Origem</p>
                <p className="text-sm text-dark-200">
                  {selectedLead.source_type === 'comment' ? 'Comentário' : 'Direct'}
                </p>
              </div>
              
              {selectedLead.interest_topic && (
                <div>
                  <p className="text-xs text-dark-500 mb-1">Interesse</p>
                  <p className="text-sm text-dark-200">{selectedLead.interest_topic}</p>
                </div>
              )}
              
              <div>
                <p className="text-xs text-dark-500 mb-1">Score de Qualificação</p>
                <p className="text-sm text-dark-200">{selectedLead.qualification_score}/100</p>
              </div>
              
              <div>
                <p className="text-xs text-dark-500 mb-1">Notas</p>
                <textarea
                  className="input w-full resize-none"
                  rows={3}
                  placeholder="Adicionar notas..."
                  defaultValue={selectedLead.notes}
                />
              </div>
            </div>
            
            <div className="flex gap-2 mt-6">
              <button
                onClick={() => setSelectedLead(null)}
                className="btn-ghost flex-1"
              >
                Fechar
              </button>
              <button
                onClick={() => {
                  updateLeadStatus(selectedLead.id, 'lost')
                  setSelectedLead(null)
                }}
                className="btn-outline-store flex-1"
              >
                Marcar Perdido
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}