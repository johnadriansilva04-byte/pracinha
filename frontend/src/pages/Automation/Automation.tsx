import { useState, useEffect } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import { Plus, Trash2, Zap, Edit, Save } from 'lucide-react'

interface AutomationRule {
  id: string
  rule_name: string
  trigger_type: 'keyword' | 'intent' | 'sentiment'
  trigger_value: string
  action_type: 'respond' | 'send_link' | 'send_whatsapp' | 'transfer_human' | 'ignore'
  action_value?: string
  response_template?: string
  is_active: boolean
  priority: number
}

interface BotConfig {
  bot_name: string
  tone: string
  automation_level: string
  use_emojis: boolean
}

export default function Automation() {
  const [botConfig, setBotConfig] = useState<BotConfig>({
    bot_name: 'Bot Instagram',
    tone: 'friendly',
    automation_level: 'automatic',
    use_emojis: true
  })
  const [rules, setRules] = useState<AutomationRule[]>([])
  const [loading, setLoading] = useState(true)
  const [showNewRule, setShowNewRule] = useState(false)
  const [editingRule, setEditingRule] = useState<AutomationRule | null>(null)
  const [newRule, setNewRule] = useState<Partial<AutomationRule>>({
    rule_name: '',
    trigger_type: 'keyword',
    trigger_value: '',
    action_type: 'respond',
    response_template: '',
    is_active: true,
    priority: 0
  })

  useEffect(() => {
    loadBotConfig()
    loadRules()
  }, [])

  const loadBotConfig = async () => {
    try {
      // API call to load bot config
      // const response = await fetch('/api/instagram/bot/config')
      // const data = await response.json()
      // setBotConfig(data.data || botConfig)
    } catch (error) {
      console.error('Error loading bot config:', error)
    }
  }

  const loadRules = async () => {
    try {
      setLoading(true)
      // API call to load automation rules
      // const response = await fetch('/api/instagram/automation/rules')
      // const data = await response.json()
      // setRules(data.data || [])
      setRules([])
    } catch (error) {
      console.error('Error loading rules:', error)
    } finally {
      setLoading(false)
    }
  }

  const saveBotConfig = async () => {
    try {
      // API call to save bot config
      // await fetch('/api/instagram/bot/config', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify(botConfig)
      // })
      alert('Configuração do bot salva com sucesso!')
    } catch (error) {
      console.error('Error saving bot config:', error)
      alert('Erro ao salvar configuração do bot.')
    }
  }

  const createRule = async () => {
    try {
      // API call to create rule
      // await fetch('/api/instagram/automation/rules', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify(newRule)
      // })
      setShowNewRule(false)
      setNewRule({
        rule_name: '',
        trigger_type: 'keyword',
        trigger_value: '',
        action_type: 'respond',
        response_template: '',
        is_active: true,
        priority: 0
      })
      loadRules()
    } catch (error) {
      console.error('Error creating rule:', error)
      alert('Erro ao criar regra.')
    }
  }

  const updateRule = async () => {
    if (!editingRule) return
    
    try {
      // API call to update rule
      // await fetch(`/api/instagram/automation/rules/${editingRule.id}`, {
      //   method: 'PUT',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify(editingRule)
      // })
      setEditingRule(null)
      loadRules()
    } catch (error) {
      console.error('Error updating rule:', error)
      alert('Erro ao atualizar regra.')
    }
  }

  const deleteRule = async () => {
    if (!confirm('Tem certeza que deseja excluir esta regra?')) return
    
    try {
      // API call to delete rule
      // await fetch(`/api/instagram/automation/rules/${ruleId}`, {
      //   method: 'DELETE'
      // })
      loadRules()
    } catch (error) {
      console.error('Error deleting rule:', error)
      alert('Erro ao excluir regra.')
    }
  }

  const toggleRuleActive = async (rule: AutomationRule) => {
    try {
      // API call to toggle rule
      // await fetch(`/api/instagram/automation/rules/${rule.id}`, {
      //   method: 'PUT',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ ...rule, is_active: !rule.is_active })
      // })
      setRules(prev => prev.map(r => 
        r.id === rule.id ? { ...r, is_active: !r.is_active } : r
      ))
    } catch (error) {
      console.error('Error toggling rule:', error)
    }
  }

  const getActionLabel = (actionType: string) => {
    switch (actionType) {
      case 'respond': return 'Responder'
      case 'send_link': return 'Enviar Link'
      case 'send_whatsapp': return 'Enviar WhatsApp'
      case 'transfer_human': return 'Transferir Humano'
      case 'ignore': return 'Ignorar'
      default: return actionType
    }
  }

  const getTriggerLabel = (triggerType: string) => {
    switch (triggerType) {
      case 'keyword': return 'Palavra-chave'
      case 'intent': return 'Intenção'
      case 'sentiment': return 'Sentimento'
      default: return triggerType
    }
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Automação"
        title="Configuração do Bot"
        description="Configure o bot automático de comentários e Direct."
      />

      {/* Bot Configuration */}
      <Panel title="Configurações do Bot" className="rounded-2xl">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Nome do Bot</label>
            <input
              type="text"
              className="input"
              value={botConfig.bot_name}
              onChange={(e) => setBotConfig({ ...botConfig, bot_name: e.target.value })}
              placeholder="Nome do seu bot"
            />
          </div>
          
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Tom de Resposta</label>
            <select
              className="input"
              value={botConfig.tone}
              onChange={(e) => setBotConfig({ ...botConfig, tone: e.target.value })}
            >
              <option value="friendly">Amigável</option>
              <option value="professional">Profissional</option>
              <option value="casual">Casual</option>
              <option value="formal">Formal</option>
            </select>
          </div>
          
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Nível de Automação</label>
            <select
              className="input"
              value={botConfig.automation_level}
              onChange={(e) => setBotConfig({ ...botConfig, automation_level: e.target.value })}
            >
              <option value="automatic">Automático (responde diretamente)</option>
              <option value="approval">Aprovação (aguarda aprovação)</option>
              <option value="manual">Manual (não responde)</option>
            </select>
          </div>
          
          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="useEmojis"
              checked={botConfig.use_emojis}
              onChange={(e) => setBotConfig({ ...botConfig, use_emojis: e.target.checked })}
              className="w-4 h-4 rounded"
            />
            <label htmlFor="useEmojis" className="text-sm text-dark-300">Usar emojis nas respostas</label>
          </div>
        </div>
        
        <div className="flex justify-end mt-6">
          <button onClick={saveBotConfig} className="btn-primary">
            <Save className="w-4 h-4 mr-2" />
            Salvar Configuração
          </button>
        </div>
      </Panel>

      {/* Automation Rules */}
      <Panel title="Regras de Automação" className="rounded-2xl">
        <div className="flex items-center justify-between mb-4">
          <p className="text-xs text-dark-500">Configure gatilhos automáticos para o bot</p>
          <button
            onClick={() => setShowNewRule(true)}
            className="btn-primary text-xs"
          >
            <Plus className="w-4 h-4 mr-2" />
            Nova Regra
          </button>
        </div>

        {loading ? (
          <div className="text-center py-8">
            <p className="text-dark-400">Carregando regras...</p>
          </div>
        ) : rules.length === 0 ? (
          <div className="text-center py-8">
            <Zap className="w-12 h-12 text-dark-600 mx-auto mb-4" />
            <p className="text-dark-400">Nenhuma regra configurada.</p>
            <p className="text-xs text-dark-500 mt-1">Crie regras para automatizar respostas do bot.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {rules.sort((a, b) => b.priority - a.priority).map((rule) => (
              <div key={rule.id} className="p-4 rounded-lg border border-dark-800 bg-dark-800/50">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        rule.is_active ? 'bg-green-500/20 text-green-400' : 'bg-dark-700 text-dark-400'
                      }`}>
                        {rule.is_active ? 'Ativo' : 'Inativo'}
                      </span>
                      <span className="text-xs text-dark-500">Prioridade: {rule.priority}</span>
                    </div>
                    
                    <h4 className="text-sm font-semibold text-dark-50 mb-2">{rule.rule_name}</h4>
                    
                    <div className="grid grid-cols-2 gap-4 text-xs">
                      <div>
                        <p className="text-dark-500 mb-1">Gatilho</p>
                        <p className="text-dark-300">
                          {getTriggerLabel(rule.trigger_type)}: <span className="text-pink-400">{rule.trigger_value}</span>
                        </p>
                      </div>
                      <div>
                        <p className="text-dark-500 mb-1">Ação</p>
                        <p className="text-dark-300">{getActionLabel(rule.action_type)}</p>
                      </div>
                    </div>
                    
                    {rule.response_template && (
                      <div className="mt-3">
                        <p className="text-dark-500 mb-1 text-xs">Resposta</p>
                        <p className="text-sm text-dark-300 line-clamp-2">{rule.response_template}</p>
                      </div>
                    )}
                  </div>

                  <div className="flex gap-2">
                    <button
                      onClick={() => toggleRuleActive(rule)}
                      className="btn-ghost text-xs"
                    >
                      {rule.is_active ? 'Pausar' : 'Ativar'}
                    </button>
                    <button
                      onClick={() => setEditingRule(rule)}
                      className="btn-ghost text-xs"
                    >
                      <Edit className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => deleteRule()}
                      className="btn-ghost text-xs text-red-400"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* New Rule Modal */}
      {showNewRule && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-dark-900 rounded-2xl p-6 max-w-md w-full">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-dark-50">Nova Regra</h3>
              <button
                onClick={() => setShowNewRule(false)}
                className="text-dark-400 hover:text-dark-50"
              >
                ✕
              </button>
            </div>
            
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Nome da Regra</label>
                <input
                  type="text"
                  className="input"
                  value={newRule.rule_name}
                  onChange={(e) => setNewRule({ ...newRule, rule_name: e.target.value })}
                  placeholder="Ex: Responder preço"
                />
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Tipo de Gatilho</label>
                <select
                  className="input"
                  value={newRule.trigger_type}
                  onChange={(e) => setNewRule({ ...newRule, trigger_type: e.target.value as any })}
                >
                  <option value="keyword">Palavra-chave</option>
                  <option value="intent">Intenção</option>
                  <option value="sentiment">Sentimento</option>
                </select>
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Valor do Gatilho</label>
                <input
                  type="text"
                  className="input"
                  value={newRule.trigger_value}
                  onChange={(e) => setNewRule({ ...newRule, trigger_value: e.target.value })}
                  placeholder="Ex: preço, quanto custa"
                />
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Tipo de Ação</label>
                <select
                  className="input"
                  value={newRule.action_type}
                  onChange={(e) => setNewRule({ ...newRule, action_type: e.target.value as any })}
                >
                  <option value="respond">Responder</option>
                  <option value="send_link">Enviar Link</option>
                  <option value="send_whatsapp">Enviar WhatsApp</option>
                  <option value="transfer_human">Transferir Humano</option>
                  <option value="ignore">Ignorar</option>
                </select>
              </div>
              
              {newRule.action_type === 'respond' && (
                <div>
                  <label className="block text-xs font-medium text-dark-300 mb-1">Resposta</label>
                  <textarea
                    className="input resize-none"
                    rows={3}
                    value={newRule.response_template}
                    onChange={(e) => setNewRule({ ...newRule, response_template: e.target.value })}
                    placeholder="Escreva a resposta do bot..."
                  />
                </div>
              )}
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Prioridade</label>
                <input
                  type="number"
                  className="input"
                  value={newRule.priority}
                  onChange={(e) => setNewRule({ ...newRule, priority: parseInt(e.target.value) || 0 })}
                  placeholder="0"
                />
              </div>
            </div>
            
            <div className="flex gap-2 mt-6">
              <button
                onClick={() => setShowNewRule(false)}
                className="btn-ghost flex-1"
              >
                Cancelar
              </button>
              <button
                onClick={createRule}
                disabled={!newRule.rule_name || !newRule.trigger_value}
                className="btn-primary flex-1"
              >
                Criar Regra
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Rule Modal */}
      {editingRule && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-dark-900 rounded-2xl p-6 max-w-md w-full">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-dark-50">Editar Regra</h3>
              <button
                onClick={() => setEditingRule(null)}
                className="text-dark-400 hover:text-dark-50"
              >
                ✕
              </button>
            </div>
            
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Nome da Regra</label>
                <input
                  type="text"
                  className="input"
                  value={editingRule.rule_name}
                  onChange={(e) => setEditingRule({ ...editingRule, rule_name: e.target.value })}
                />
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Tipo de Gatilho</label>
                <select
                  className="input"
                  value={editingRule.trigger_type}
                  onChange={(e) => setEditingRule({ ...editingRule, trigger_type: e.target.value as any })}
                >
                  <option value="keyword">Palavra-chave</option>
                  <option value="intent">Intenção</option>
                  <option value="sentiment">Sentimento</option>
                </select>
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Valor do Gatilho</label>
                <input
                  type="text"
                  className="input"
                  value={editingRule.trigger_value}
                  onChange={(e) => setEditingRule({ ...editingRule, trigger_value: e.target.value })}
                />
              </div>
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Tipo de Ação</label>
                <select
                  className="input"
                  value={editingRule.action_type}
                  onChange={(e) => setEditingRule({ ...editingRule, action_type: e.target.value as any })}
                >
                  <option value="respond">Responder</option>
                  <option value="send_link">Enviar Link</option>
                  <option value="send_whatsapp">Enviar WhatsApp</option>
                  <option value="transfer_human">Transferir Humano</option>
                  <option value="ignore">Ignorar</option>
                </select>
              </div>
              
              {editingRule.action_type === 'respond' && (
                <div>
                  <label className="block text-xs font-medium text-dark-300 mb-1">Resposta</label>
                  <textarea
                    className="input resize-none"
                    rows={3}
                    value={editingRule.response_template}
                    onChange={(e) => setEditingRule({ ...editingRule, response_template: e.target.value })}
                  />
                </div>
              )}
              
              <div>
                <label className="block text-xs font-medium text-dark-300 mb-1">Prioridade</label>
                <input
                  type="number"
                  className="input"
                  value={editingRule.priority}
                  onChange={(e) => setEditingRule({ ...editingRule, priority: parseInt(e.target.value) || 0 })}
                />
              </div>
            </div>
            
            <div className="flex gap-2 mt-6">
              <button
                onClick={() => setEditingRule(null)}
                className="btn-ghost flex-1"
              >
                Cancelar
              </button>
              <button
                onClick={updateRule}
                className="btn-primary flex-1"
              >
                Salvar Alterações
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}