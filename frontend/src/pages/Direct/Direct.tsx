import { useState, useEffect } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import { MessageSquare, Send, Clock, Bot, UserCheck, Phone } from 'lucide-react'

interface Conversation {
  id: string
  participant_username: string
  participant_id: string
  last_message: string
  last_message_timestamp: string
  status: 'active' | 'archived' | 'closed'
  is_bot_handled: boolean
  needs_human_attention: boolean
}

interface Message {
  id: string
  direction: 'inbound' | 'outbound'
  message_text: string
  attachment_url?: string
  timestamp: string
  is_from_bot: boolean
}

export default function Direct() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedConversation, setSelectedConversation] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [newMessage, setNewMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    loadConversations()
  }, [])

  useEffect(() => {
    if (selectedConversation) {
      loadMessages()
    }
  }, [selectedConversation])

  const loadConversations = async () => {
    try {
      setLoading(true)
      // API call to load conversations
      // const response = await fetch('/api/instagram/direct/conversations')
      // const data = await response.json()
      // setConversations(data.data || [])
      setConversations([])
    } catch (error) {
      console.error('Error loading conversations:', error)
    } finally {
      setLoading(false)
    }
  }

  const loadMessages = async () => {
    try {
      // API call to load messages
      // const response = await fetch(`/api/instagram/direct/conversations/${conversationId}/messages`)
      // const data = await response.json()
      // setMessages(data.data || [])
      setMessages([])
    } catch (error) {
      console.error('Error loading messages:', error)
    }
  }

  const handleSendMessage = async () => {
    if (!newMessage.trim() || !selectedConversation) return

    try {
      setSending(true)
      // API call to send message
      // const response = await fetch('/api/instagram/direct/send', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({
      //     conversationId: selectedConversation.id,
      //     text: newMessage
      //   })
      // })
      
      // Add message to local state
      const tempMessage: Message = {
        id: Date.now().toString(),
        direction: 'outbound',
        message_text: newMessage,
        timestamp: new Date().toISOString(),
        is_from_bot: false
      }
      
      setMessages(prev => [...prev, tempMessage])
      setNewMessage('')
    } catch (error) {
      console.error('Error sending message:', error)
    } finally {
      setSending(false)
    }
  }

  const handleBotTakeover = async (conversation: Conversation) => {
    try {
      // API call to let bot handle conversation
      // await fetch(`/api/instagram/direct/conversations/${conversation.id}/bot-takeover`, {
      //   method: 'POST'
      // })
      
      setConversations(prev => prev.map(c => 
        c.id === conversation.id 
          ? { ...c, is_bot_handled: true, needs_human_attention: false }
          : c
      ))
    } catch (error) {
      console.error('Error with bot takeover:', error)
    }
  }

  const handleHumanTakeover = async (conversation: Conversation) => {
    try {
      // API call to take over from bot
      // await fetch(`/api/instagram/direct/conversations/${conversation.id}/human-takeover`, {
      //   method: 'POST'
      // })
      
      setConversations(prev => prev.map(c => 
        c.id === conversation.id 
          ? { ...c, is_bot_handled: false, needs_human_attention: false }
          : c
      ))
    } catch (error) {
      console.error('Error with human takeover:', error)
    }
  }

  const handleSendWhatsApp = async () => {
    try {
      // API call to send WhatsApp link
      // await fetch(`/api/instagram/direct/conversations/${conversation.id}/send-whatsapp`, {
      //   method: 'POST'
      // })
      
      // Add system message
      const systemMessage: Message = {
        id: Date.now().toString(),
        direction: 'outbound',
        message_text: 'Link do WhatsApp enviado! 📱',
        timestamp: new Date().toISOString(),
        is_from_bot: true
      }
      
      setMessages(prev => [...prev, systemMessage])
    } catch (error) {
      console.error('Error sending WhatsApp link:', error)
    }
  }

  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMins = Math.floor(diffMs / 60000)
    const diffHours = Math.floor(diffMs / 3600000)
    const diffDays = Math.floor(diffMs / 86400000)

    if (diffMins < 1) return 'Agora'
    if (diffMins < 60) return `${diffMins}m`
    if (diffHours < 24) return `${diffHours}h`
    if (diffDays < 7) return `${diffDays}d`
    return date.toLocaleDateString('pt-BR')
  }

  const activeCount = conversations.filter(c => c.status === 'active').length
  const needsHumanCount = conversations.filter(c => c.needs_human_attention).length
  const botHandledCount = conversations.filter(c => c.is_bot_handled).length

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Direct"
        title="Caixa de Entrada do Direct"
        description="Gerencie as conversas do Direct do Instagram."
      />

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <MessageSquare className="w-5 h-5 text-dark-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{activeCount}</p>
              <p className="text-xs text-dark-500">Ativas</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Bot className="w-5 h-5 text-green-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{botHandledCount}</p>
              <p className="text-xs text-dark-500">Bot</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <UserCheck className="w-5 h-5 text-red-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{needsHumanCount}</p>
              <p className="text-xs text-dark-500">Precisa Humano</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Clock className="w-5 h-5 text-yellow-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{conversations.length}</p>
              <p className="text-xs text-dark-500">Total</p>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Conversations List */}
        <Panel title="Conversas" className="rounded-2xl md:col-span-1">
          {loading ? (
            <div className="text-center py-12">
              <p className="text-dark-400">Carregando conversas...</p>
            </div>
          ) : conversations.length === 0 ? (
            <div className="text-center py-12">
              <MessageSquare className="w-12 h-12 text-dark-600 mx-auto mb-4" />
              <p className="text-dark-400">Nenhuma conversa ainda.</p>
            </div>
          ) : (
            <div className="space-y-2 max-h-[600px] overflow-y-auto">
              {conversations.map((conversation) => (
                <div
                  key={conversation.id}
                  onClick={() => setSelectedConversation(conversation)}
                  className={`p-3 rounded-lg cursor-pointer transition-all ${
                    selectedConversation?.id === conversation.id
                      ? 'bg-pink-500/20 border border-pink-500'
                      : 'bg-dark-800/50 hover:bg-dark-800 border border-transparent'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <div className="w-8 h-8 rounded-full bg-gradient-to-br from-pink-500 to-purple-500 flex items-center justify-center text-white text-sm font-bold">
                        {conversation.participant_username[0]?.toUpperCase()}
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-dark-50">{conversation.participant_username}</p>
                        <p className="text-xs text-dark-500">{formatDate(conversation.last_message_timestamp)}</p>
                      </div>
                    </div>
                    <div className="flex gap-1">
                      {conversation.is_bot_handled && (
                        <Bot className="w-3 h-3 text-green-400" />
                      )}
                      {conversation.needs_human_attention && (
                        <UserCheck className="w-3 h-3 text-red-400" />
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-dark-400 truncate">{conversation.last_message}</p>
                </div>
              ))}
            </div>
          )}
        </Panel>

        {/* Messages */}
        <Panel title="Mensagens" className="rounded-2xl md:col-span-2">
          {!selectedConversation ? (
            <div className="text-center py-12">
              <MessageSquare className="w-12 h-12 text-dark-600 mx-auto mb-4" />
              <p className="text-dark-400">Selecione uma conversa para ver as mensagens.</p>
            </div>
          ) : (
            <div className="flex flex-col h-[600px]">
              {/* Conversation Header */}
              <div className="p-4 border-b border-dark-800 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-pink-500 to-purple-500 flex items-center justify-center text-white font-bold">
                    {selectedConversation.participant_username[0]?.toUpperCase()}
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-dark-50">{selectedConversation.participant_username}</p>
                    <div className="flex items-center gap-2">
                      {selectedConversation.is_bot_handled && (
                        <StatusBadge tone="green">Bot</StatusBadge>
                      )}
                      {selectedConversation.needs_human_attention && (
                        <StatusBadge tone="red">Precisa Humano</StatusBadge>
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex gap-2">
                  {selectedConversation.is_bot_handled ? (
                    <button
                      onClick={() => handleHumanTakeover(selectedConversation)}
                      className="btn-ghost text-xs"
                    >
                      <UserCheck className="w-4 h-4" />
                    </button>
                  ) : (
                    <button
                      onClick={() => handleBotTakeover(selectedConversation)}
                      className="btn-ghost text-xs"
                    >
                      <Bot className="w-4 h-4" />
                    </button>
                  )}
                  <button
                    onClick={() => handleSendWhatsApp()}
                    className="btn-ghost text-xs"
                  >
                    <Phone className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Messages List */}
              <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 ? (
                  <div className="text-center py-8">
                    <p className="text-dark-400">Nenhuma mensagem ainda.</p>
                  </div>
                ) : (
                  messages.map((message) => (
                    <div
                      key={message.id}
                      className={`flex ${message.direction === 'inbound' ? 'justify-start' : 'justify-end'}`}
                    >
                      <div
                        className={`max-w-[70%] p-3 rounded-lg ${
                          message.direction === 'inbound'
                            ? 'bg-dark-800 text-dark-200'
                            : 'bg-pink-600 text-white'
                        }`}
                      >
                        {message.attachment_url && (
                          <img src={message.attachment_url} alt="Attachment" className="max-w-full rounded mb-2" />
                        )}
                        <p className="text-sm">{message.message_text}</p>
                        <div className="flex items-center justify-between mt-1">
                          <p className="text-xs opacity-70">{formatDate(message.timestamp)}</p>
                          {message.is_from_bot && (
                            <Bot className="w-3 h-3 ml-2" />
                          )}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Message Input */}
              <div className="p-4 border-t border-dark-800">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newMessage}
                    onChange={(e) => setNewMessage(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                    placeholder="Digite sua mensagem..."
                    className="input flex-1"
                    disabled={sending}
                  />
                  <button
                    onClick={handleSendMessage}
                    disabled={sending || !newMessage.trim()}
                    className="btn-primary"
                  >
                    <Send className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  )
}