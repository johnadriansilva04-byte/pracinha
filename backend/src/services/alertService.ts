import { supabase } from '../db'

interface Alert {
  id: string
  connection_id: string
  alert_type: string
  severity: 'info' | 'warning' | 'error' | 'critical'
  title: string
  message: string
  related_id?: string
  is_read: boolean
  is_resolved: boolean
  resolved_at?: string
  created_at: string
}

class AlertService {
  async createAlert(
    connectionId: string,
    alertType: string,
    title: string,
    message: string,
    severity: 'info' | 'warning' | 'error' | 'critical' = 'info',
    relatedId?: string
  ): Promise<void> {
    try {
      await supabase
        .from('alerts')
        .insert({
          connection_id: connectionId,
          alert_type: alertType,
          severity,
          title,
          message,
          related_id: relatedId,
          is_read: false,
          is_resolved: false
        })
    } catch (error) {
      console.error('Error creating alert:', error)
    }
  }

  async getUnreadAlerts(connectionId: string): Promise<Alert[]> {
    try {
      const { data, error } = await supabase
        .from('alerts')
        .select('*')
        .eq('connection_id', connectionId)
        .eq('is_read', false)
        .eq('is_resolved', false)
        .order('created_at', { ascending: false })

      if (error) throw error

      return data || []
    } catch (error) {
      console.error('Error getting unread alerts:', error)
      return []
    }
  }

  async getRecentAlerts(connectionId: string, limit: number = 20): Promise<Alert[]> {
    try {
      const { data, error } = await supabase
        .from('alerts')
        .select('*')
        .eq('connection_id', connectionId)
        .order('created_at', { ascending: false })
        .limit(limit)

      if (error) throw error

      return data || []
    } catch (error) {
      console.error('Error getting recent alerts:', error)
      return []
    }
  }

  async markAsRead(alertId: string): Promise<void> {
    try {
      await supabase
        .from('alerts')
        .update({ is_read: true })
        .eq('id', alertId)
    } catch (error) {
      console.error('Error marking alert as read:', error)
    }
  }

  async markAllAsRead(connectionId: string): Promise<void> {
    try {
      await supabase
        .from('alerts')
        .update({ is_read: true })
        .eq('connection_id', connectionId)
        .eq('is_read', false)
    } catch (error) {
      console.error('Error marking all alerts as read:', error)
    }
  }

  async resolveAlert(alertId: string): Promise<void> {
    try {
      await supabase
        .from('alerts')
        .update({
          is_resolved: true,
          resolved_at: new Date().toISOString()
        })
        .eq('id', alertId)
    } catch (error) {
      console.error('Error resolving alert:', error)
    }
  }

  async deleteOldAlerts(connectionId: string, daysToKeep: number = 30): Promise<void> {
    try {
      const cutoffDate = new Date()
      cutoffDate.setDate(cutoffDate.getDate() - daysToKeep)

      await supabase
        .from('alerts')
        .delete()
        .eq('connection_id', connectionId)
        .lt('created_at', cutoffDate.toISOString())
        .eq('is_resolved', true)
    } catch (error) {
      console.error('Error deleting old alerts:', error)
    }
  }

  // Automatic alert generation methods
  async checkConnectionHealth(connectionId: string): Promise<void> {
    try {
      const { data: connection } = await supabase
        .from('instagram_connections')
        .select('*')
        .eq('id', connectionId)
        .single()

      if (!connection) return

      if (connection.connection_status === 'error') {
        await this.createAlert(
          connectionId,
          'connection_error',
          'Erro de Conexão',
          `Erro na conexão com Instagram: ${connection.last_error || 'Desconhecido'}`,
          'error'
        )
      }

      if (connection.connection_status === 'disconnected') {
        await this.createAlert(
          connectionId,
          'connection_disconnected',
          'Instagram Desconectado',
          'Sua conta do Instagram está desconectada. Reconecte para continuar operando.',
          'warning'
        )
      }

      // Check if sync is too old
      if (connection.last_sync) {
        const lastSync = new Date(connection.last_sync)
        const now = new Date()
        const hoursSinceSync = (now.getTime() - lastSync.getTime()) / (1000 * 60 * 60)

        if (hoursSinceSync > 24) {
          await this.createAlert(
            connectionId,
            'sync_warning',
            'Sincronização Atrasada',
            `A última sincronização foi há ${Math.floor(hoursSinceSync)} horas. Verifique a conexão.`,
            'warning'
          )
        }
      }
    } catch (error) {
      console.error('Error checking connection health:', error)
    }
  }

  async checkForNewComments(connectionId: string): Promise<void> {
    try {
      const { data: comments } = await supabase
        .from('instagram_comments')
        .select('*')
        .eq('connection_id', connectionId)
        .eq('status', 'pending')
      // .gt('timestamp', new Date(Date.now() - 3600000).toISOString()) // Last hour

      if (comments && comments.length > 0) {
        // Only alert if there are many pending comments
        if (comments.length >= 5) {
          await this.createAlert(
            connectionId,
            'new_comments',
            'Novos Comentários',
            `Você tem ${comments.length} comentários pendentes de resposta.`,
            'info'
          )
        }
      }
    } catch (error) {
      console.error('Error checking for new comments:', error)
    }
  }

  async checkForHumanAttentionNeeded(connectionId: string): Promise<void> {
    try {
      // Check comments needing human attention
      const { data: comments } = await supabase
        .from('instagram_comments')
        .select('id')
        .eq('connection_id', connectionId)
        .eq('status', 'needs_human')

      // Check conversations needing human attention
      const { data: conversations } = await supabase
        .from('instagram_direct_conversations')
        .select('id')
        .eq('connection_id', connectionId)
        .eq('needs_human_attention', true)

      const totalNeedingAttention = (comments?.length || 0) + (conversations?.length || 0)

      if (totalNeedingAttention > 0) {
        await this.createAlert(
          connectionId,
          'needs_human',
          'Atendimento Humano Necessário',
          `Você tem ${totalNeedingAttention} interações que precisam de atendimento humano.`,
          'warning'
        )
      }
    } catch (error) {
      console.error('Error checking for human attention needed:', error)
    }
  }

  async checkForPerformanceIssues(connectionId: string): Promise<void> {
    try {
      // Get recent metrics
      const { data: metrics } = await supabase
        .from('instagram_metrics')
        .select('*')
        .eq('connection_id', connectionId)
        .order('metric_date', { ascending: false })
        .limit(7)

      if (!metrics || metrics.length < 2) return

      const current = metrics[0]
      const previous = metrics[metrics.length - 1]

      // Check for significant drops
      const reachDrop = previous.reach > 0 ? ((current.reach - previous.reach) / previous.reach) * 100 : 0
      const engagementDrop = previous.engagement_rate > 0 ? ((current.engagement_rate - previous.engagement_rate) / previous.engagement_rate) * 100 : 0

      if (reachDrop < -30) {
        await this.createAlert(
          connectionId,
          'performance_drop',
          'Queda de Alcance',
          `O alcance caiu ${Math.abs(reachDrop).toFixed(1)}% em relação ao período anterior.`,
          'warning'
        )
      }

      if (engagementDrop < -20) {
        await this.createAlert(
          connectionId,
          'engagement_drop',
          'Queda de Engajamento',
          `O engajamento caiu ${Math.abs(engagementDrop).toFixed(1)}% em relação ao período anterior.`,
          'warning'
        )
      }
    } catch (error) {
      console.error('Error checking for performance issues:', error)
    }
  }

  async checkForHighPerformingContent(connectionId: string): Promise<void> {
    try {
      const { data: content } = await supabase
        .from('instagram_content')
        .select('*')
        .eq('connection_id', connectionId)
        .order('timestamp', { ascending: false })
        .limit(20)

      if (!content || content.length === 0) return

      // Calculate average engagement
      const avgEngagement = content.reduce((sum, item) => sum + (item.engagement_rate || 0), 0) / content.length

      // Find content performing significantly above average
      const topPerformers = content.filter(item => 
        (item.engagement_rate || 0) > avgEngagement * 1.5
      )

      if (topPerformers.length > 0) {
        const topContent = topPerformers[0]
        await this.createAlert(
          connectionId,
          'high_performing_content',
          'Contúdo de Alto Desempenho',
          `Seu ${topContent.content_type} está com ${(topContent.engagement_rate || 0).toFixed(2)}% de engajamento, muito acima da média.`,
          'info'
        )
      }
    } catch (error) {
      console.error('Error checking for high performing content:', error)
    }
  }

  async runAutomaticChecks(connectionId: string): Promise<void> {
    try {
      await this.checkConnectionHealth(connectionId)
      await this.checkForNewComments(connectionId)
      await this.checkForHumanAttentionNeeded(connectionId)
      await this.checkForPerformanceIssues(connectionId)
      await this.checkForHighPerformingContent(connectionId)
    } catch (error) {
      console.error('Error running automatic checks:', error)
    }
  }
}

export const alertService = new AlertService()