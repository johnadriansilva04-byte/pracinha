import { useState } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import { useIntegrationStatus } from '../../hooks/useIntegrationStatus'

export default function Settings() {
  const { status: instaStatus } = useIntegrationStatus('instagram')
  
  const [instagramConfig, setInstagramConfig] = useState({
    appId: '',
    appSecret: '',
    businessAccountId: '',
    accessToken: ''
  })

  const [whatsappConfig, setWhatsappConfig] = useState({
    number: '',
    link: '',
    message: 'Olá! Vim pelo Instagram e gostaria de saber mais.'
  })

  const [botConfig, setBotConfig] = useState({
    name: 'Bot Instagram',
    tone: 'friendly',
    formality: 'casual',
    emojis: true,
    maxLength: 280,
    automationLevel: 'automatic'
  })

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Configurações"
        title="Configurações do Instagram"
        description="Conecte sua conta e configure o sistema."
        right={
          <StatusBadge tone={instaStatus === 'online' ? 'green' : 'red'}>
            {instaStatus === 'online' ? '🟢 ONLINE' : '🔴 OFFLINE'}
          </StatusBadge>
        }
      />

      {/* Conexão Instagram */}
      <Panel title="Conexão com Instagram" className="rounded-2xl">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Facebook App ID</label>
            <input
              type="text"
              className="input"
              value={instagramConfig.appId}
              onChange={(e) => setInstagramConfig({ ...instagramConfig, appId: e.target.value })}
              placeholder="Seu App ID do Facebook Developer"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Facebook App Secret</label>
            <input
              type="password"
              className="input"
              value={instagramConfig.appSecret}
              onChange={(e) => setInstagramConfig({ ...instagramConfig, appSecret: e.target.value })}
              placeholder="Seu App Secret do Facebook Developer"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Instagram Business Account ID</label>
            <input
              type="text"
              className="input"
              value={instagramConfig.businessAccountId}
              onChange={(e) => setInstagramConfig({ ...instagramConfig, businessAccountId: e.target.value })}
              placeholder="ID da sua conta Business do Instagram"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Access Token</label>
            <input
              type="password"
              className="input"
              value={instagramConfig.accessToken}
              onChange={(e) => setInstagramConfig({ ...instagramConfig, accessToken: e.target.value })}
              placeholder="Token de acesso de longa duração"
            />
          </div>
          <button className="btn-primary w-full">
            Conectar Instagram
          </button>
        </div>
      </Panel>

      {/* Configuração WhatsApp */}
      <Panel title="Configuração de WhatsApp" className="rounded-2xl">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Número do WhatsApp</label>
            <input
              type="text"
              className="input"
              value={whatsappConfig.number}
              onChange={(e) => setWhatsappConfig({ ...whatsappConfig, number: e.target.value })}
              placeholder="+55 11 99999-9999"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Link do WhatsApp</label>
            <input
              type="text"
              className="input"
              value={whatsappConfig.link}
              onChange={(e) => setWhatsappConfig({ ...whatsappConfig, link: e.target.value })}
              placeholder="https://wa.me/5511999999999"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Mensagem Pré-preenchida</label>
            <textarea
              className="input"
              rows={3}
              value={whatsappConfig.message}
              onChange={(e) => setWhatsappConfig({ ...whatsappConfig, message: e.target.value })}
              placeholder="Mensagem que será enviada automaticamente"
            />
          </div>
        </div>
      </Panel>

      {/* Configuração do Bot */}
      <Panel title="Configuração do Bot" className="rounded-2xl">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-dark-300 mb-1">Nome do Bot</label>
            <input
              type="text"
              className="input"
              value={botConfig.name}
              onChange={(e) => setBotConfig({ ...botConfig, name: e.target.value })}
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
              value={botConfig.automationLevel}
              onChange={(e) => setBotConfig({ ...botConfig, automationLevel: e.target.value })}
            >
              <option value="automatic">Automático (responde diretamente)</option>
              <option value="approval">Aprovação (aguarda aprovação)</option>
              <option value="manual">Manual (não responde)</option>
            </select>
          </div>
          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="emojis"
              checked={botConfig.emojis}
              onChange={(e) => setBotConfig({ ...botConfig, emojis: e.target.checked })}
              className="w-4 h-4 rounded"
            />
            <label htmlFor="emojis" className="text-sm text-dark-300">Usar emojis nas respostas</label>
          </div>
        </div>
      </Panel>

      <button className="btn-primary w-full">Salvar configurações</button>
    </div>
  )
}