import { supabase } from '../db'

interface BotResponse {
  action: 'respond' | 'send_link' | 'send_whatsapp' | 'transfer_human' | 'ignore'
  responseText?: string
  link?: string
  confidence: number
  reasoning: string
}

interface BotContext {
  connectionId: string
  message: string
  conversationHistory?: any[]
  userName?: string
  userId?: string
}

class BotService {
  async generateResponse(context: BotContext): Promise<BotResponse> {
    try {
      // Get bot configuration
      const { data: botConfig } = await supabase
        .from('bot_configurations')
        .select('*')
        .eq('connection_id', context.connectionId)
        .single()

      if (!botConfig) {
        return {
          action: 'transfer_human',
          confidence: 0.5,
          reasoning: 'Bot não configurado'
        }
      }

      // Check automation level
      if (botConfig.automation_level === 'manual') {
        return {
          action: 'transfer_human',
          confidence: 1.0,
          reasoning: 'Automação manual configurada'
        }
      }

      // Get knowledge base
      const { data: knowledgeBase } = await supabase
        .from('bot_knowledge_base')
        .select('*')
        .eq('connection_id', context.connectionId)
        .eq('is_active', true)

      // Get automation rules
      const { data: rules } = await supabase
        .from('automation_rules')
        .select('*')
        .eq('connection_id', context.connectionId)
        .eq('is_active', true)
        .order('priority', { ascending: false })

      // Analyze message intent
      const intent = this.analyzeIntent(context.message, rules || [])

      // Check for keyword triggers
      const keywordRule = this.findKeywordTrigger(context.message, rules || [])
      if (keywordRule) {
        return this.executeRule(keywordRule, botConfig)
      }

      // Check knowledge base for answers
      const knowledgeAnswer = this.findKnowledgeAnswer(context.message, knowledgeBase || [])
      if (knowledgeAnswer) {
        return {
          action: 'respond',
          responseText: this.formatResponse(knowledgeAnswer.answer, botConfig),
          confidence: 0.8,
          reasoning: 'Resposta encontrada na base de conhecimento'
        }
      }

      // Default responses based on intent
      switch (intent) {
        case 'price':
        case 'product':
        case 'catalog':
          return {
            action: 'send_whatsapp',
            confidence: 0.7,
            reasoning: 'Intenção comercial detectada'
          }
        
        case 'complaint':
        case 'negative':
          return {
            action: 'transfer_human',
            confidence: 0.9,
            reasoning: 'Sentimento negativo detectado'
          }
        
        case 'greeting':
          return {
            action: 'respond',
            responseText: this.formatResponse(
              botConfig.tone === 'friendly' 
                ? 'Oi! 👋 Como posso te ajudar?' 
                : 'Olá! Como posso ajudar?',
              botConfig
            ),
            confidence: 0.8,
            reasoning: 'Saudação detectada'
          }
        
        default:
          return {
            action: 'transfer_human',
            confidence: 0.6,
            reasoning: 'Intenção não identificada com confiança'
          }
      }
    } catch (error) {
      console.error('Bot service error:', error)
      return {
        action: 'transfer_human',
        confidence: 0.5,
        reasoning: 'Erro no processamento do bot'
      }
    }
  }

  private analyzeIntent(message: string, rules: any[]): string {
    const lowerMessage = message.toLowerCase()
    
    // Price/intent keywords
    if (lowerMessage.includes('preço') || lowerMessage.includes('quanto') || lowerMessage.includes('valor') || lowerMessage.includes('custa')) {
      return 'price'
    }
    
    // Product keywords
    if (lowerMessage.includes('produto') || lowerMessage.includes('catálogo') || lowerMessage.includes('loja')) {
      return 'product'
    }
    
    // Complaint keywords
    if (lowerMessage.includes('reclamação') || lowerMessage.includes('problema') || lowerMessage.includes('ruim') || lowerMessage.includes('péssimo')) {
      return 'complaint'
    }
    
    // Greeting keywords
    if (lowerMessage.includes('oi') || lowerMessage.includes('olá') || lowerMessage.includes('bom dia') || lowerMessage.includes('boa tarde')) {
      return 'greeting'
    }
    
    return 'unknown'
  }

  private findKeywordTrigger(message: string, rules: any[]): any | null {
    const lowerMessage = message.toLowerCase()
    
    for (const rule of rules) {
      if (rule.trigger_type === 'keyword') {
        const keywords = rule.trigger_value.split(',').map((k: string) => k.trim().toLowerCase())
        if (keywords.some((keyword: string) => lowerMessage.includes(keyword))) {
          return rule
        }
      }
    }
    
    return null
  }

  private findKnowledgeAnswer(message: string, knowledgeBase: any[]): any | null {
    const lowerMessage = message.toLowerCase()
    
    for (const item of knowledgeBase) {
      const keywords = item.keywords || []
      const questionLower = item.question.toLowerCase()
      
      // Check if message contains keywords or matches question
      if (keywords.some((keyword: string) => lowerMessage.includes(keyword.toLowerCase())) ||
          lowerMessage.includes(questionLower) ||
          questionLower.includes(lowerMessage)) {
        return item
      }
    }
    
    return null
  }

  private executeRule(rule: any, botConfig: any): BotResponse {
    switch (rule.action_type) {
      case 'respond':
        return {
          action: 'respond',
          responseText: this.formatResponse(rule.response_template || rule.action_value, botConfig),
          confidence: 0.9,
          reasoning: `Regra acionada: ${rule.rule_name}`
        }
      
      case 'send_link':
        return {
          action: 'send_link',
          link: rule.action_value,
          confidence: 0.9,
          reasoning: `Regra de link acionada: ${rule.rule_name}`
        }
      
      case 'send_whatsapp':
        return {
          action: 'send_whatsapp',
          confidence: 0.9,
          reasoning: `Regra de WhatsApp acionada: ${rule.rule_name}`
        }
      
      case 'transfer_human':
        return {
          action: 'transfer_human',
          confidence: 1.0,
          reasoning: `Regra de transferência acionada: ${rule.rule_name}`
        }
      
      case 'ignore':
        return {
          action: 'ignore',
          confidence: 0.9,
          reasoning: `Regra de ignorar acionada: ${rule.rule_name}`
        }
      
      default:
        return {
          action: 'transfer_human',
          confidence: 0.5,
          reasoning: 'Ação de regra desconhecida'
        }
    }
  }

  private formatResponse(text: string, botConfig: any): string {
    let response = text
    
    // Add emojis if enabled
    if (botConfig?.use_emojis && !this.hasEmojis(response)) {
      response = this.addEmojis(response, botConfig)
    }
    
    // Truncate if too long
    if (botConfig?.max_response_length && response.length > botConfig.max_response_length) {
      response = response.substring(0, botConfig.max_response_length - 3) + '...'
    }
    
    return response
  }

  private hasEmojis(text: string): boolean {
    const emojiRegex = /[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F1E0}-\u{1F1FF}]/u
    return emojiRegex.test(text)
  }

  private addEmojis(text: string, botConfig: any): string {
    // Simple emoji addition based on tone
    const emojiMap: Record<string, string> = {
      'friendly': '😊',
      'professional': '👋',
      'casual': '👍',
      'formal': ''
    }
    
    const emoji = emojiMap[botConfig?.tone || 'friendly'] || ''
    return emoji ? `${text} ${emoji}` : text
  }

  async saveConversationMemory(conversationId: string, contextKey: string, contextValue: string, expiresAt?: Date): Promise<void> {
    await supabase
      .from('bot_conversation_memory')
      .insert({
        conversation_id: conversationId,
        context_key: contextKey,
        context_value: contextValue,
        expires_at: expiresAt?.toISOString()
      })
  }

  async getConversationMemory(conversationId: string): Promise<Record<string, string>> {
    const { data } = await supabase
      .from('bot_conversation_memory')
      .select('*')
      .eq('conversation_id', conversationId)
      .gt('expires_at', new Date().toISOString())

    const memory: Record<string, string> = {}
    if (data) {
      data.forEach(item => {
        memory[item.context_key] = item.context_value
      })
    }
    
    return memory
  }

  async clearExpiredMemory(): Promise<void> {
    await supabase
      .from('bot_conversation_memory')
      .delete()
      .lt('expires_at', new Date().toISOString())
  }
}

export const botService = new BotService()