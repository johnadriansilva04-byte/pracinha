import { useState, useEffect } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import StatusBadge from '../../components/ui/StatusBadge'
import { MessageSquare, Send, Clock, Bot, UserCheck } from 'lucide-react'

interface Comment {
  id: string
  username: string
  user_id: string
  comment_text: string
  timestamp: string
  status: 'pending' | 'responded' | 'ignored' | 'needs_human'
  response_text?: string
  responded_at?: string
  responded_by_bot: boolean
  content_id?: string
}

export default function Comments() {
  const [comments, setComments] = useState<Comment[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedComment, setSelectedComment] = useState<Comment | null>(null)
  const [responseText, setResponseText] = useState('')
  const [sending, setSending] = useState(false)

  useEffect(() => {
    loadComments()
  }, [])

  const loadComments = async () => {
    try {
      setLoading(true)
      // API call to load comments
      // const response = await fetch('/api/instagram/comments')
      // const data = await response.json()
      // setComments(data.data || [])
      setComments([])
    } catch (error) {
      console.error('Error loading comments:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleRespond = async (comment: Comment) => {
    if (!responseText.trim()) return

    try {
      setSending(true)
      // API call to respond to comment
      // const response = await fetch('/api/instagram/comments/reply', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({
      //     commentId: comment.id,
      //     message: responseText
      //   })
      // })
      
      // Update local state
      setComments(prev => prev.map(c => 
        c.id === comment.id 
          ? { 
              ...c, 
              status: 'responded', 
              response_text: responseText, 
              responded_at: new Date().toISOString(),
              responded_by_bot: false 
            }
          : c
      ))
      
      setResponseText('')
      setSelectedComment(null)
    } catch (error) {
      console.error('Error responding to comment:', error)
    } finally {
      setSending(false)
    }
  }

  const handleBotRespond = async (comment: Comment) => {
    try {
      setSending(true)
      // API call to trigger bot response
      // const response = await fetch('/api/instagram/comments/bot-respond', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ commentId: comment.id })
      // })
      
      // Update local state
      setComments(prev => prev.map(c => 
        c.id === comment.id 
          ? { 
              ...c, 
              status: 'responded', 
              responded_by_bot: true 
            }
          : c
      ))
    } catch (error) {
      console.error('Error with bot response:', error)
    } finally {
      setSending(false)
    }
  }

  const handleTransferToHuman = async (comment: Comment) => {
    try {
      // API call to transfer to human
      // await fetch('/api/instagram/comments/transfer-human', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ commentId: comment.id })
      // })
      
      setComments(prev => prev.map(c => 
        c.id === comment.id 
          ? { ...c, status: 'needs_human' }
          : c
      ))
    } catch (error) {
      console.error('Error transferring to human:', error)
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

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'pending':
        return <StatusBadge tone="yellow">Pendente</StatusBadge>
      case 'responded':
        return <StatusBadge tone="green">Respondido</StatusBadge>
      case 'ignored':
        return <StatusBadge tone="slate">Ignorado</StatusBadge>
      case 'needs_human':
        return <StatusBadge tone="red">Precisa Humano</StatusBadge>
      default:
        return <StatusBadge tone="slate">{status}</StatusBadge>
    }
  }

  const pendingCount = comments.filter(c => c.status === 'pending').length
  const needsHumanCount = comments.filter(c => c.status === 'needs_human').length

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        zone="instagram"
        zoneLabel="INSTAGRAM · Comentários"
        title="Central de Comentários"
        description="Gerencie e responda aos comentários do Instagram."
      />

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <MessageSquare className="w-5 h-5 text-dark-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{comments.length}</p>
              <p className="text-xs text-dark-500">Total</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Clock className="w-5 h-5 text-yellow-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{pendingCount}</p>
              <p className="text-xs text-dark-500">Pendentes</p>
            </div>
          </div>
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <Bot className="w-5 h-5 text-green-400" />
            <div>
              <p className="text-2xl font-bold text-dark-50">{comments.filter(c => c.responded_by_bot).length}</p>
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
      </div>

      {/* Comments List */}
      <Panel title="Caixa de Entrada" className="rounded-2xl">
        {loading ? (
          <div className="text-center py-12">
            <p className="text-dark-400">Carregando comentários...</p>
          </div>
        ) : comments.length === 0 ? (
          <div className="text-center py-12">
            <MessageSquare className="w-12 h-12 text-dark-600 mx-auto mb-4" />
            <p className="text-dark-400">Nenhum comentário ainda.</p>
            <p className="text-xs text-dark-500 mt-1">Os comentários aparecerão após a sincronização.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {comments.map((comment) => (
              <div
                key={comment.id}
                className={`p-4 rounded-lg border transition-all ${
                  selectedComment?.id === comment.id
                    ? 'border-pink-500 bg-pink-500/10'
                    : 'border-dark-800 bg-dark-800/50 hover:border-dark-700'
                }`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <div className="w-8 h-8 rounded-full bg-gradient-to-br from-pink-500 to-purple-500 flex items-center justify-center text-white text-sm font-bold">
                        {comment.username[0]?.toUpperCase()}
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-dark-50">{comment.username}</p>
                        <p className="text-xs text-dark-500">{formatDate(comment.timestamp)}</p>
                      </div>
                      {getStatusBadge(comment.status)}
                    </div>
                    <p className="text-sm text-dark-200 mb-2">{comment.comment_text}</p>
                    
                    {comment.response_text && (
                      <div className="mt-3 p-3 rounded-lg bg-dark-900/50 border border-dark-700">
                        <div className="flex items-center gap-2 mb-1">
                          {comment.responded_by_bot ? (
                            <Bot className="w-4 h-4 text-green-400" />
                          ) : (
                            <UserCheck className="w-4 h-4 text-blue-400" />
                          )}
                          <p className="text-xs text-dark-500">
                            {comment.responded_by_bot ? 'Resposta do Bot' : 'Sua resposta'}
                          </p>
                        </div>
                        <p className="text-sm text-dark-300">{comment.response_text}</p>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-col gap-2">
                    {comment.status === 'pending' && (
                      <>
                        <button
                          onClick={() => handleBotRespond(comment)}
                          disabled={sending}
                          className="btn-ghost text-xs"
                        >
                          <Bot className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleTransferToHuman(comment)}
                          disabled={sending}
                          className="btn-ghost text-xs"
                        >
                          <UserCheck className="w-4 h-4" />
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => setSelectedComment(comment)}
                      className="btn-primary text-xs"
                    >
                      <Send className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {selectedComment?.id === comment.id && (
                  <div className="mt-4 pt-4 border-t border-dark-700">
                    <textarea
                      value={responseText}
                      onChange={(e) => setResponseText(e.target.value)}
                      placeholder="Escreva sua resposta..."
                      className="input w-full resize-none"
                      rows={3}
                    />
                    <div className="flex justify-end gap-2 mt-2">
                      <button
                        onClick={() => setSelectedComment(null)}
                        className="btn-ghost text-xs"
                      >
                        Cancelar
                      </button>
                      <button
                        onClick={() => handleRespond(comment)}
                        disabled={sending || !responseText.trim()}
                        className="btn-primary text-xs"
                      >
                        {sending ? 'Enviando...' : 'Responder'}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  )
}