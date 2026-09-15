import { supabase } from '../db'

interface DiagnosticResult {
  metric_name: string
  current_value: number
  previous_value: number
  change_percent: number
  interpretation: string
  recommendation: string
}

class DiagnosticService {
  async generateDiagnostics(connectionId: string): Promise<DiagnosticResult[]> {
    const diagnostics: DiagnosticResult[] = []
    
    try {
      // Get metrics for the last 30 days
      const thirtyDaysAgo = new Date()
      thirtyDaysAgo.setDate(thirtyDaysAgo.getDate() - 30)
      
      const { data: metrics, error } = await supabase
        .from('instagram_metrics')
        .select('*')
        .eq('connection_id', connectionId)
        .gte('metric_date', thirtyDaysAgo.toISOString().split('T')[0])
        .order('metric_date', { ascending: false })
        .limit(30)

      if (error || !metrics || metrics.length < 2) {
        return diagnostics
      }

      // Get current and previous period metrics
      const currentMetrics = metrics[0]
      const previousMetrics = metrics[metrics.length - 1]

      // Analyze followers growth
      const followersGrowth = this.analyzeMetric(
        'followers',
        currentMetrics.followers,
        previousMetrics.followers
      )
      if (followersGrowth) diagnostics.push(followersGrowth)

      // Analyze reach
      const reachAnalysis = this.analyzeMetric(
        'reach',
        currentMetrics.reach,
        previousMetrics.reach
      )
      if (reachAnalysis) diagnostics.push(reachAnalysis)

      // Analyze engagement rate
      const engagementAnalysis = this.analyzeMetric(
        'engagement_rate',
        currentMetrics.engagement_rate || 0,
        previousMetrics.engagement_rate || 0
      )
      if (engagementAnalysis) diagnostics.push(engagementAnalysis)

      // Analyze impressions
      const impressionsAnalysis = this.analyzeMetric(
        'impressions',
        currentMetrics.impressions,
        previousMetrics.impressions
      )
      if (impressionsAnalysis) diagnostics.push(impressionsAnalysis)

      // Analyze profile views
      const profileViewsAnalysis = this.analyzeMetric(
        'profile_views',
        currentMetrics.profile_views,
        previousMetrics.profile_views
      )
      if (profileViewsAnalysis) diagnostics.push(profileViewsAnalysis)

      // Analyze interactions
      const interactionsAnalysis = this.analyzeMetric(
        'total_interactions',
        currentMetrics.total_interactions,
        previousMetrics.total_interactions
      )
      if (interactionsAnalysis) diagnostics.push(interactionsAnalysis)

      // Store diagnostics in database
      const today = new Date().toISOString().split('T')[0]
      for (const diagnostic of diagnostics) {
        await supabase
          .from('diagnostics')
          .upsert({
            connection_id: connectionId,
            diagnostic_date: today,
            metric_name: diagnostic.metric_name,
            current_value: diagnostic.current_value,
            previous_value: diagnostic.previous_value,
            change_percent: diagnostic.change_percent,
            interpretation: diagnostic.interpretation,
            recommendation: diagnostic.recommendation
          }, {
            onConflict: 'connection_id,diagnostic_date,metric_name'
          })
      }

      return diagnostics
    } catch (error) {
      console.error('Error generating diagnostics:', error)
      return diagnostics
    }
  }

  private analyzeMetric(
    metricName: string,
    currentValue: number,
    previousValue: number
  ): DiagnosticResult | null {
    if (previousValue === 0) {
      return null
    }

    const changePercent = ((currentValue - previousValue) / previousValue) * 100
    const interpretation = this.generateInterpretation(metricName, changePercent, currentValue)
    const recommendation = this.generateRecommendation(metricName, changePercent, currentValue)

    return {
      metric_name: metricName,
      current_value: currentValue,
      previous_value: previousValue,
      change_percent: Math.round(changePercent * 100) / 100,
      interpretation,
      recommendation
    }
  }

  private generateInterpretation(metricName: string, changePercent: number, currentValue: number): string {
    const absChange = Math.abs(changePercent)
    
    if (absChange < 5) {
      return `O ${metricName} permaneceu estável (${changePercent > 0 ? '+' : ''}${changePercent.toFixed(1)}%).`
    }

    if (changePercent > 20) {
      return `O ${metricName} aumentou significativamente (+${changePercent.toFixed(1)}%).`
    }

    if (changePercent > 10) {
      return `O ${metricName} aumentou (+${changePercent.toFixed(1)}%).`
    }

    if (changePercent > 0) {
      return `O ${metricName} teve um leve aumento (+${changePercent.toFixed(1)}%).`
    }

    if (changePercent < -20) {
      return `O ${metricName} caiu significativamente (${changePercent.toFixed(1)}%).`
    }

    if (changePercent < -10) {
      return `O ${metricName} caiu (${changePercent.toFixed(1)}%).`
    }

    return `O ${metricName} teve uma leve queda (${changePercent.toFixed(1)}%).`
  }

  private generateRecommendation(metricName: string, changePercent: number, currentValue: number): string {
    // Specific recommendations based on metric and change
    switch (metricName) {
      case 'followers':
        if (changePercent < -5) {
          return 'Analise seu conteúdo recente e considere ajustar sua estratégia para recuperar seguidores.'
        }
        if (changePercent > 10) {
          return 'Continue com a estratégia atual, está funcionando bem!'
        }
        return 'Mantenha a consistência nas publicações para crescimento sustentável.'

      case 'engagement_rate':
        if (changePercent < -5) {
          return 'Experimente diferentes formatos de conteúdo (Reels, Stories) e interaja mais com seguidores.'
        }
        if (currentValue < 2) {
          return 'O engajamento está baixo. Tente usar mais chamadas para ação e perguntas nos captions.'
        }
        if (changePercent > 10) {
          return 'Ótimo engajamento! Continue criando conteúdo que gera interação.'
        }
        return 'Monitor quais tipos de conteúdo geram mais engajamento e foque neles.'

      case 'reach':
        if (changePercent < -10) {
          return 'Considere usar hashtags relevantes, interagir com perfis similares e postar nos horários de pico.'
        }
        if (changePercent > 20) {
          return 'Excelente alcance! O algoritmo está favorecendo seu conteúdo.'
        }
        return 'Analise quais posts tiveram maior alcance e replique os elementos de sucesso.'

      case 'profile_views':
        if (changePercent < -10) {
          return 'Revise seu bio e perfil. Certifique-se de que está claro e atraente.'
        }
        if (changePercent > 15) {
          return 'Muitas pessoas estão visitando seu perfil! Certifique-se de que o bio está otimizado.'
        }
        return 'Use stories e call-to-actions no bio para direcionar tráfego ao perfil.'

      case 'impressions':
        if (changePercent < -15) {
          return 'A frequência de impressões caiu. Considere aumentar a frequência de publicações.'
        }
        if (changePercent > 20) {
          return 'Impressões em alta! Seu conteúdo está sendo visto por mais pessoas.'
        }
        return 'Monitore os horários de publicação para maximizar impressões.'

      default:
        if (changePercent < -10) {
          return 'Analise as possíveis causas da queda e ajuste sua estratégia.'
        }
        if (changePercent > 10) {
          return 'Continue com a estratégia atual, está gerando resultados positivos.'
        }
        return 'Monitore essa métrica regularmente para identificar tendências.'
    }
  }

  async getContentPerformanceInsights(connectionId: string): Promise<any[]> {
    try {
      const { data: content, error } = await supabase
        .from('instagram_content')
        .select('*')
        .eq('connection_id', connectionId)
        .order('timestamp', { ascending: false })
        .limit(20)

      if (error || !content || content.length === 0) {
        return []
      }

      const insights = []

      // Calculate average performance
      const avgEngagement = content.reduce((sum, item) => sum + (item.engagement_rate || 0), 0) / content.length
      const avgReach = content.reduce((sum, item) => sum + (item.reach || 0), 0) / content.length
      const avgLikes = content.reduce((sum, item) => sum + item.likes_count, 0) / content.length

      // Find top performing content
      const topByEngagement = [...content].sort((a, b) => (b.engagement_rate || 0) - (a.engagement_rate || 0))[0]
      const topByReach = [...content].sort((a, b) => (b.reach || 0) - (a.reach || 0))[0]
      const topByLikes = [...content].sort((a, b) => b.likes_count - a.likes_count)[0]

      if (topByEngagement) {
        insights.push({
          type: 'top_engagement',
          message: `Seu conteúdo com maior engajamento foi ${topByEngagement.content_type} com ${(topByEngagement.engagement_rate || 0).toFixed(2)}% de engajamento.`,
          content_id: topByEngagement.id
        })
      }

      if (topByReach) {
        insights.push({
          type: 'top_reach',
          message: `Seu conteúdo com maior alcance foi ${topByReach.content_type} com ${topByReach.reach || 0} pessoas alcançadas.`,
          content_id: topByReach.id
        })
      }

      // Analyze content type performance
      const performanceByType = content.reduce((acc, item) => {
        if (!acc[item.content_type]) {
          acc[item.content_type] = {
            count: 0,
            totalEngagement: 0,
            totalReach: 0
          }
        }
        acc[item.content_type].count++
        acc[item.content_type].totalEngagement += item.engagement_rate || 0
        acc[item.content_type].totalReach += item.reach || 0
        return acc
      }, {} as Record<string, any>)

      for (const [type, data] of Object.entries(performanceByType)) {
        if ((data as any).count > 0) {
          const avgTypeEngagement = (data as any).totalEngagement / (data as any).count
          
          if (avgTypeEngagement > avgEngagement * 1.2) {
            insights.push({
              type: 'format_performance',
              message: `${type} está gerando ${(avgTypeEngagement / avgEngagement * 100 - 100).toFixed(0)}% mais engajamento que a média.`,
              format: type
            })
          }
        }
      }

      return insights
    } catch (error) {
      console.error('Error generating content insights:', error)
      return []
    }
  }

  async getRecentDiagnostics(connectionId: string, days: number = 7): Promise<any[]> {
    try {
      const startDate = new Date()
      startDate.setDate(startDate.getDate() - days)

      const { data, error } = await supabase
        .from('diagnostics')
        .select('*')
        .eq('connection_id', connectionId)
        .gte('diagnostic_date', startDate.toISOString().split('T')[0])
        .order('diagnostic_date', { ascending: false })

      if (error) throw error

      return data || []
    } catch (error) {
      console.error('Error getting recent diagnostics:', error)
      return []
    }
  }
}

export const diagnosticService = new DiagnosticService()