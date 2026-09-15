import { Response, NextFunction } from 'express'
import { AuthRequest } from '../middleware/auth'
import { supabase } from '../db'
import { createError } from '../middleware/errorHandler'
import { instagramApiService } from '../services/instagramApi'

export async function connectInstagram(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { appId, appSecret, businessAccountId, accessToken } = req.body
    const userId = req.user?.id

    if (!appId || !appSecret || !businessAccountId || !accessToken) {
      throw createError('Campos obrigatórios: appId, appSecret, businessAccountId, accessToken', 400)
    }

    // Configure Instagram API service
    instagramApiService.configure({
      appId,
      appSecret,
      businessAccountId,
      accessToken
    })

    // Test connection
    const isConnected = await instagramApiService.testConnection()
    if (!isConnected) {
      throw createError('Falha ao conectar com Instagram. Verifique suas credenciais.', 400)
    }

    // Get profile info
    const profile = await instagramApiService.getProfile()

    // Check if connection already exists for this user
    const { data: existingConnection } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .single()

    let connectionData

    if (existingConnection) {
      // Update existing connection
      const { data, error } = await supabase
        .from('instagram_connections')
        .update({
          business_account_id: businessAccountId,
          username: profile.username,
          profile_picture_url: profile.profile_picture_url,
          access_token: accessToken,
          app_id: appId,
          app_secret: appSecret,
          connection_status: 'connected',
          last_sync: new Date().toISOString(),
          updated_at: new Date().toISOString()
        })
        .eq('id', existingConnection.id)
        .select()
        .single()

      if (error) throw error
      connectionData = data
    } else {
      // Create new connection
      const { data, error } = await supabase
        .from('instagram_connections')
        .insert({
          user_id: userId,
          business_account_id: businessAccountId,
          username: profile.username,
          profile_picture_url: profile.profile_picture_url,
          access_token: accessToken,
          app_id: appId,
          app_secret: appSecret,
          connection_status: 'connected',
          last_sync: new Date().toISOString()
        })
        .select()
        .single()

      if (error) throw error
      connectionData = data
    }

    res.json({
      success: true,
      data: connectionData,
      profile
    })
  } catch (error) {
    next(error)
  }
}

export async function disconnectInstagram(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    const { error } = await supabase
      .from('instagram_connections')
      .update({
        connection_status: 'disconnected',
        updated_at: new Date().toISOString()
      })
      .eq('user_id', userId)

    if (error) throw error

    res.json({
      success: true,
      message: 'Instagram desconectado com sucesso'
    })
  } catch (error) {
    next(error)
  }
}

export async function getConnectionStatus(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    const { data, error } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .single()

    if (error) {
      if (error.code === 'PGRST116') {
        // No connection found
        return res.json({
          success: true,
          data: {
            status: 'not_configured',
            connection: null
          }
        })
      }
      throw error
    }

    // Reconfigure API service if connection exists
    if (data && data.connection_status === 'connected') {
      instagramApiService.configure({
        appId: data.app_id,
        appSecret: data.app_secret,
        businessAccountId: data.business_account_id,
        accessToken: data.access_token
      })
    }

    res.json({
      success: true,
      data: {
        status: data.connection_status,
        connection: data
      }
    })
  } catch (error) {
    next(error)
  }
}

export async function getMetrics(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { period = 'day' } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Get metrics from Instagram
    const metrics = await instagramApiService.getMetrics(period as string)

    // Store metrics in database
    const today = new Date().toISOString().split('T')[0]
    
    const metricData = {
      connection_id: connection.id,
      metric_date: today,
      followers: 0, // Will be updated from profile
      reach: 0,
      impressions: 0,
      profile_views: 0,
      website_clicks: 0,
      get_directions_clicks: 0,
      email_contacts: 0,
      phone_call_clicks: 0,
      engagement_rate: 0,
      total_interactions: 0,
      likes: 0,
      comments: 0,
      shares: 0,
      saves: 0
    }

    // Parse Instagram metrics
    metrics.insights.forEach((insight: any) => {
      const value = insight.values[0]?.value || 0
      switch (insight.name) {
        case 'impressions':
          metricData.impressions = value
          break
        case 'reach':
          metricData.reach = value
          break
        case 'profile_views':
          metricData.profile_views = value
          break
        case 'website_clicks':
          metricData.website_clicks = value
          break
        case 'get_directions_clicks':
          metricData.get_directions_clicks = value
          break
        case 'email_contacts':
          metricData.email_contacts = value
          break
        case 'phone_call_clicks':
          metricData.phone_call_clicks = value
          break
      }
    })

    // Upsert metrics
    const { error: upsertError } = await supabase
      .from('instagram_metrics')
      .upsert(metricData, {
        onConflict: 'connection_id,metric_date'
      })

    if (upsertError) throw upsertError

    // Update last sync
    await supabase
      .from('instagram_connections')
      .update({ last_sync: new Date().toISOString() })
      .eq('id', connection.id)

    res.json({
      success: true,
      data: metrics,
      stored: metricData
    })
  } catch (error) {
    next(error)
  }
}

export async function getMedia(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { limit = 25 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Get media from Instagram
    const mediaList = await instagramApiService.getMedia(Number(limit))

    // Store media in database
    for (const media of mediaList) {
      const mediaData = {
        connection_id: connection.id,
        instagram_id: media.id,
        content_type: media.media_type.toUpperCase(),
        media_url: media.media_url,
        caption: media.caption,
        timestamp: media.timestamp,
        likes_count: media.like_count,
        comments_count: media.comments_count,
        permalink: media.permalink
      }

      await supabase
        .from('instagram_content')
        .upsert(mediaData, {
          onConflict: 'instagram_id'
        })
    }

    res.json({
      success: true,
      data: mediaList
    })
  } catch (error) {
    next(error)
  }
}

export async function getComments(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { mediaId } = req.params

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Get comments from Instagram
    const comments = await instagramApiService.getComments(mediaId)

    // Store comments in database
    for (const comment of comments) {
      const commentData = {
        connection_id: connection.id,
        instagram_comment_id: comment.id,
        username: comment.from.username,
        user_id: comment.from.id,
        comment_text: comment.text,
        timestamp: comment.timestamp,
        status: 'pending'
      }

      await supabase
        .from('instagram_comments')
        .upsert(commentData, {
          onConflict: 'instagram_comment_id'
        })
    }

    res.json({
      success: true,
      data: comments
    })
  } catch (error) {
    next(error)
  }
}

export async function replyToComment(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { commentId, message } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Reply to comment
    const result = await instagramApiService.replyToComment(commentId, message)

    // Update comment in database
    await supabase
      .from('instagram_comments')
      .update({
        response_text: message,
        responded_at: new Date().toISOString(),
        responded_by_bot: false,
        status: 'responded'
      })
      .eq('instagram_comment_id', commentId)

    res.json({
      success: true,
      data: result
    })
  } catch (error) {
    next(error)
  }
}

export async function getCommentsList(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { status, limit = 50 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    // Build query
    let query = supabase
      .from('instagram_comments')
      .select('*')
      .eq('connection_id', connection.id)
      .order('timestamp', { ascending: false })
      .limit(Number(limit))

    if (status) {
      query = query.eq('status', status)
    }

    const { data, error } = await query

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

export async function botRespondToComment(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { commentId } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Get comment
    const { data: comment, error: commentError } = await supabase
      .from('instagram_comments')
      .select('*')
      .eq('instagram_comment_id', commentId)
      .single()

    if (commentError || !comment) {
      throw createError('Comentário não encontrado', 404)
    }

    // Get bot configuration
    const { data: botConfig } = await supabase
      .from('bot_configurations')
      .select('*')
      .eq('connection_id', connection.id)
      .single()

    if (!botConfig || botConfig.automation_level === 'manual') {
      throw createError('Bot não configurado ou em modo manual', 400)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Generate bot response using bot service
    const { botService } = await import('../services/botService')
    const botResponse = await botService.generateResponse({
      connectionId: connection.id,
      message: comment.comment_text,
      userName: comment.username,
      userId: comment.user_id
    })

    if (botResponse.action !== 'respond' || !botResponse.responseText) {
      // Transfer to human if bot can't respond
      await supabase
        .from('instagram_comments')
        .update({ status: 'needs_human' })
        .eq('instagram_comment_id', commentId)

      return res.json({
        success: true,
        data: {
          action: 'transferred_to_human',
          reasoning: botResponse.reasoning
        }
      })
    }

    // Reply to comment
    const result = await instagramApiService.replyToComment(commentId, botResponse.responseText)

    // Update comment in database
    await supabase
      .from('instagram_comments')
      .update({
        response_text: botResponse.responseText,
        responded_at: new Date().toISOString(),
        responded_by_bot: true,
        status: 'responded'
      })
      .eq('instagram_comment_id', commentId)

    res.json({
      success: true,
      data: {
        result,
        botResponse
      }
    })
  } catch (error) {
    next(error)
  }
}

export async function transferCommentToHuman(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { commentId } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Update comment status
    const { error } = await supabase
      .from('instagram_comments')
      .update({ status: 'needs_human' })
      .eq('instagram_comment_id', commentId)

    if (error) throw error

    res.json({
      success: true,
      message: 'Comentário transferido para atendimento humano'
    })
  } catch (error) {
    next(error)
  }
}

// Direct/Messaging endpoints
export async function getDirectConversations(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { status, limit = 20 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    // Build query
    let query = supabase
      .from('instagram_direct_conversations')
      .select('*')
      .eq('connection_id', connection.id)
      .order('last_message_timestamp', { ascending: false })
      .limit(Number(limit))

    if (status) {
      query = query.eq('status', status)
    }

    const { data, error } = await query

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

export async function getDirectMessages(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { conversationId } = req.params
    const userId = req.user?.id

    // Verify conversation belongs to user
    const { data: conversation, error: conversationError } = await supabase
      .from('instagram_direct_conversations')
      .select('*, connection_id')
      .eq('id', conversationId)
      .single()

    if (conversationError || !conversation) {
      throw createError('Conversa não encontrada', 404)
    }

    // Verify connection belongs to user
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('user_id')
      .eq('id', conversation.connection_id)
      .single()

    if (connectionError || !connection || connection.user_id !== userId) {
      throw createError('Acesso negado', 403)
    }

    // Get messages
    const { data: messages, error } = await supabase
      .from('instagram_direct_messages')
      .select('*')
      .eq('conversation_id', conversationId)
      .order('timestamp', { ascending: true })

    if (error) throw error

    res.json({
      success: true,
      data: messages || []
    })
  } catch (error) {
    next(error)
  }
}

export async function sendDirectMessage(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { conversationId, text } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Get conversation
    const { data: conversation, error: conversationError } = await supabase
      .from('instagram_direct_conversations')
      .select('*')
      .eq('id', conversationId)
      .single()

    if (conversationError || !conversation) {
      throw createError('Conversa não encontrada', 404)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Send message via Instagram API
    const result = await instagramApiService.sendDirectMessage(conversation.participant_id, text)

    // Store message in database
    const { data: message, error: messageError } = await supabase
      .from('instagram_direct_messages')
      .insert({
        conversation_id: conversationId,
        instagram_message_id: result.id || Date.now().toString(),
        direction: 'outbound',
        message_text: text,
        timestamp: new Date().toISOString(),
        is_from_bot: false
      })
      .select()
      .single()

    if (messageError) throw messageError

    // Update conversation
    await supabase
      .from('instagram_direct_conversations')
      .update({
        last_message: text,
        last_message_timestamp: new Date().toISOString(),
        updated_at: new Date().toISOString()
      })
      .eq('id', conversationId)

    res.json({
      success: true,
      data: message
    })
  } catch (error) {
    next(error)
  }
}

export async function botTakeoverConversation(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { conversationId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Update conversation
    const { error } = await supabase
      .from('instagram_direct_conversations')
      .update({
        is_bot_handled: true,
        needs_human_attention: false,
        updated_at: new Date().toISOString()
      })
      .eq('id', conversationId)

    if (error) throw error

    res.json({
      success: true,
      message: 'Bot assumiu a conversa'
    })
  } catch (error) {
    next(error)
  }
}

export async function humanTakeoverConversation(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { conversationId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Update conversation
    const { error } = await supabase
      .from('instagram_direct_conversations')
      .update({
        is_bot_handled: false,
        needs_human_attention: false,
        updated_at: new Date().toISOString()
      })
      .eq('id', conversationId)

    if (error) throw error

    res.json({
      success: true,
      message: 'Humano assumiu a conversa'
    })
  } catch (error) {
    next(error)
  }
}

export async function sendWhatsAppLink(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { conversationId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Get WhatsApp configuration
    const { data: whatsappConfig, error: whatsappError } = await supabase
      .from('whatsapp_configuration')
      .select('*')
      .eq('connection_id', connection.id)
      .single()

    if (whatsappError || !whatsappConfig) {
      throw createError('WhatsApp não configurado', 400)
    }

    // Get conversation
    const { data: conversation, error: conversationError } = await supabase
      .from('instagram_direct_conversations')
      .select('*')
      .eq('id', conversationId)
      .single()

    if (conversationError || !conversation) {
      throw createError('Conversa não encontrada', 404)
    }

    // Configure API service
    instagramApiService.configure({
      appId: connection.app_id,
      appSecret: connection.app_secret,
      businessAccountId: connection.business_account_id,
      accessToken: connection.access_token
    })

    // Send WhatsApp link message
    const whatsappMessage = `${whatsappConfig.default_message}\n\n${whatsappConfig.whatsapp_link}`
    const result = await instagramApiService.sendDirectMessage(conversation.participant_id, whatsappMessage)

    // Store message in database
    await supabase
      .from('instagram_direct_messages')
      .insert({
        conversation_id: conversationId,
        instagram_message_id: result.id || Date.now().toString(),
        direction: 'outbound',
        message_text: whatsappMessage,
        timestamp: new Date().toISOString(),
        is_from_bot: true
      })

    // Update conversation
    await supabase
      .from('instagram_direct_conversations')
      .update({
        last_message: 'Link do WhatsApp enviado',
        last_message_timestamp: new Date().toISOString(),
        updated_at: new Date().toISOString()
      })
      .eq('id', conversationId)

    // Create or update lead
    await supabase
      .from('leads')
      .upsert({
        connection_id: connection.id,
        username: conversation.participant_username,
        instagram_user_id: conversation.participant_id,
        source_type: 'direct',
        source_id: conversationId,
        status: 'sent_whatsapp',
        sent_to_whatsapp_at: new Date().toISOString()
      }, {
        onConflict: 'instagram_user_id'
      })

    res.json({
      success: true,
      message: 'Link do WhatsApp enviado com sucesso'
    })
  } catch (error) {
    next(error)
  }
}

// Leads endpoints
export async function getLeads(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { status, limit = 50 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    // Build query
    let query = supabase
      .from('leads')
      .select('*')
      .eq('connection_id', connection.id)
      .order('created_at', { ascending: false })
      .limit(Number(limit))

    if (status) {
      query = query.eq('status', status)
    }

    const { data, error } = await query

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

export async function updateLeadStatus(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { leadId } = req.params
    const { status, notes } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Update lead
    const updateData: any = {
      status,
      updated_at: new Date().toISOString()
    }

    if (status === 'converted') {
      updateData.converted_at = new Date().toISOString()
    }

    if (notes !== undefined) {
      updateData.notes = notes
    }

    const { error } = await supabase
      .from('leads')
      .update(updateData)
      .eq('id', leadId)
      .eq('connection_id', connection.id)

    if (error) throw error

    res.json({
      success: true,
      message: 'Status do lead atualizado com sucesso'
    })
  } catch (error) {
    next(error)
  }
}

export async function sendLeadToWhatsApp(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { leadId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Get lead
    const { data: lead, error: leadError } = await supabase
      .from('leads')
      .select('*')
      .eq('id', leadId)
      .eq('connection_id', connection.id)
      .single()

    if (leadError || !lead) {
      throw createError('Lead não encontrado', 404)
    }

    // Get WhatsApp configuration
    const { data: whatsappConfig, error: whatsappError } = await supabase
      .from('whatsapp_configuration')
      .select('*')
      .eq('connection_id', connection.id)
      .single()

    if (whatsappError || !whatsappConfig) {
      throw createError('WhatsApp não configurado', 400)
    }

    // Update lead status
    const { error } = await supabase
      .from('leads')
      .update({
        status: 'sent_whatsapp',
        sent_to_whatsapp_at: new Date().toISOString(),
        updated_at: new Date().toISOString()
      })
      .eq('id', leadId)

    if (error) throw error

    res.json({
      success: true,
      message: 'Lead enviado para WhatsApp com sucesso',
      whatsappLink: whatsappConfig.whatsapp_link
    })
  } catch (error) {
    next(error)
  }
}

// Diagnostics endpoints
export async function getDiagnostics(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { days = 7 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    // Get diagnostics
    const { diagnosticService } = await import('../services/diagnosticService')
    const diagnostics = await diagnosticService.getRecentDiagnostics(connection.id, Number(days))

    res.json({
      success: true,
      data: diagnostics
    })
  } catch (error) {
    next(error)
  }
}

export async function generateDiagnostics(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Generate diagnostics
    const { diagnosticService } = await import('../services/diagnosticService')
    const diagnostics = await diagnosticService.generateDiagnostics(connection.id)

    // Get content insights
    const contentInsights = await diagnosticService.getContentPerformanceInsights(connection.id)

    res.json({
      success: true,
      data: {
        diagnostics,
        contentInsights
      }
    })
  } catch (error) {
    next(error)
  }
}

// Content ranking endpoints
export async function getContentRanking(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { period = '30d', type = 'all', limit = 50 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    // Calculate date range based on period
    const startDate = new Date()
    switch (period) {
      case '7d':
        startDate.setDate(startDate.getDate() - 7)
        break
      case '30d':
        startDate.setDate(startDate.getDate() - 30)
        break
      case '90d':
        startDate.setDate(startDate.getDate() - 90)
        break
      case 'all':
        startDate.setFullYear(startDate.getFullYear() - 10) // Show all
        break
    }

    // Build query
    let query = supabase
      .from('instagram_content')
      .select('*')
      .eq('connection_id', connection.id)
      .gte('timestamp', startDate.toISOString())
      .order('engagement_rate', { ascending: false })
      .limit(Number(limit))

    if (type !== 'all' && typeof type === 'string') {
      query = query.eq('content_type', type.toUpperCase())
    }

    const { data, error } = await query

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

// Automation rules endpoints
export async function getAutomationRules(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    const { data, error } = await supabase
      .from('automation_rules')
      .select('*')
      .eq('connection_id', connection.id)
      .order('priority', { ascending: false })

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

export async function createAutomationRule(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { rule_name, trigger_type, trigger_value, action_type, action_value, response_template, priority, is_active } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { data, error } = await supabase
      .from('automation_rules')
      .insert({
        connection_id: connection.id,
        rule_name,
        trigger_type,
        trigger_value,
        action_type,
        action_value,
        response_template,
        priority: priority || 0,
        is_active: is_active !== undefined ? is_active : true
      })
      .select()
      .single()

    if (error) throw error

    res.json({
      success: true,
      data
    })
  } catch (error) {
    next(error)
  }
}

export async function updateAutomationRule(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { ruleId } = req.params
    const { rule_name, trigger_type, trigger_value, action_type, action_value, response_template, priority, is_active } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { data, error } = await supabase
      .from('automation_rules')
      .update({
        rule_name,
        trigger_type,
        trigger_value,
        action_type,
        action_value,
        response_template,
        priority,
        is_active,
        updated_at: new Date().toISOString()
      })
      .eq('id', ruleId)
      .eq('connection_id', connection.id)
      .select()
      .single()

    if (error) throw error

    res.json({
      success: true,
      data
    })
  } catch (error) {
    next(error)
  }
}

export async function deleteAutomationRule(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { ruleId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { error } = await supabase
      .from('automation_rules')
      .delete()
      .eq('id', ruleId)
      .eq('connection_id', connection.id)

    if (error) throw error

    res.json({
      success: true,
      message: 'Regra excluída com sucesso'
    })
  } catch (error) {
    next(error)
  }
}

// Bot configuration endpoints
export async function getBotConfig(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: null
      })
    }

    const { data, error } = await supabase
      .from('bot_configurations')
      .select('*')
      .eq('connection_id', connection.id)
      .single()

    if (error) {
      if (error.code === 'PGRST116') {
        // No bot config found
        return res.json({
          success: true,
          data: null
        })
      }
      throw error
    }

    res.json({
      success: true,
      data
    })
  } catch (error) {
    next(error)
  }
}

export async function saveBotConfig(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { bot_name, tone, formality, use_emojis, max_response_length, automation_level, personality, forbidden_words } = req.body
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Check if bot config exists
    const { data: existingConfig } = await supabase
      .from('bot_configurations')
      .select('id')
      .eq('connection_id', connection.id)
      .single()

    let result
    if (existingConfig) {
      // Update existing config
      const { data, error } = await supabase
        .from('bot_configurations')
        .update({
          bot_name,
          tone,
          formality,
          use_emojis,
          max_response_length,
          automation_level,
          personality,
          forbidden_words,
          updated_at: new Date().toISOString()
        })
        .eq('id', existingConfig.id)
        .select()
        .single()

      if (error) throw error
      result = data
    } else {
      // Create new config
      const { data, error } = await supabase
        .from('bot_configurations')
        .insert({
          connection_id: connection.id,
          bot_name: bot_name || 'Bot Instagram',
          tone: tone || 'friendly',
          formality: formality || 'casual',
          use_emojis: use_emojis !== undefined ? use_emojis : true,
          max_response_length: max_response_length || 280,
          automation_level: automation_level || 'automatic',
          personality,
          forbidden_words
        })
        .select()
        .single()

      if (error) throw error
      result = data
    }

    res.json({
      success: true,
      data: result
    })
  } catch (error) {
    next(error)
  }
}

// Alerts endpoints
export async function getAlerts(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    const { unread_only = false, limit = 20 } = req.query

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      return res.json({
        success: true,
        data: []
      })
    }

    let query = supabase
      .from('alerts')
      .select('*')
      .eq('connection_id', connection.id)
      .order('created_at', { ascending: false })
      .limit(Number(limit))

    if (unread_only === 'true') {
      query = query.eq('is_read', false)
    }

    const { data, error } = await query

    if (error) throw error

    res.json({
      success: true,
      data: data || []
    })
  } catch (error) {
    next(error)
  }
}

export async function markAlertAsRead(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { alertId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { error } = await supabase
      .from('alerts')
      .update({ is_read: true })
      .eq('id', alertId)
      .eq('connection_id', connection.id)

    if (error) throw error

    res.json({
      success: true,
      message: 'Alerta marcado como lido'
    })
  } catch (error) {
    next(error)
  }
}

export async function markAllAlertsAsRead(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { error } = await supabase
      .from('alerts')
      .update({ is_read: true })
      .eq('connection_id', connection.id)
      .eq('is_read', false)

    if (error) throw error

    res.json({
      success: true,
      message: 'Todos os alertas marcados como lidos'
    })
  } catch (error) {
    next(error)
  }
}

export async function resolveAlert(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { alertId } = req.params
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('id')
      .eq('user_id', userId)
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    const { error } = await supabase
      .from('alerts')
      .update({
        is_resolved: true,
        resolved_at: new Date().toISOString()
      })
      .eq('id', alertId)
      .eq('connection_id', connection.id)

    if (error) throw error

    res.json({
      success: true,
      message: 'Alerta resolvido'
    })
  } catch (error) {
    next(error)
  }
}

export async function runAlertChecks(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id

    // Get connection
    const { data: connection, error: connectionError } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .eq('connection_status', 'connected')
      .single()

    if (connectionError || !connection) {
      throw createError('Instagram não conectado', 400)
    }

    // Run automatic alert checks
    const { alertService } = await import('../services/alertService')
    await alertService.runAutomaticChecks(connection.id)

    res.json({
      success: true,
      message: 'Verificações de alerta executadas com sucesso'
    })
  } catch (error) {
    next(error)
  }
}