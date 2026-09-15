import { Response, NextFunction } from 'express'
import { AuthRequest } from '../middleware/auth'
import { supabase } from '../db'
import { createError } from '../middleware/errorHandler'
import { instagramApiService } from '../services/instagramApi'

export async function checkIntegrationHealth(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const { type } = req.params
    
    if (type !== 'instagram') {
      return res.json({ 
        success: true, 
        data: { status: 'not_supported' } 
      })
    }
    
    const userId = req.user?.id
    
    const { data: connection, error } = await supabase
      .from('instagram_connections')
      .select('*')
      .eq('user_id', userId)
      .single()
    
    if (error || !connection) {
      return res.json({ 
        success: true, 
        data: { status: 'not_configured' } 
      })
    }
    
    let healthStatus = 'offline'
    let errorMessage = null
    
    try {
      if (connection.connection_status === 'connected' && connection.access_token) {
        instagramApiService.configure({
          appId: connection.app_id,
          appSecret: connection.app_secret,
          businessAccountId: connection.business_account_id,
          accessToken: connection.access_token
        })
        
        const isConnected = await instagramApiService.testConnection()
        healthStatus = isConnected ? 'online' : 'offline'
      } else {
        healthStatus = 'offline'
        errorMessage = 'Conexão não ativa'
      }
    } catch (e: any) {
      healthStatus = 'offline'
      errorMessage = e.message || 'Erro ao conectar com Instagram'
    }
    
    await supabase
      .from('instagram_connections')
      .update({
        connection_status: healthStatus,
        last_check: new Date().toISOString(),
        last_error: errorMessage
      })
      .eq('id', connection.id)
    
    res.json({ 
      success: true, 
      data: { 
        status: healthStatus,
        last_check: new Date().toISOString(),
        error: errorMessage
      } 
    })
  } catch (error) {
    next(error)
  }
}

export async function getAllHealthStatus(req: AuthRequest, res: Response, next: NextFunction) {
  try {
    const userId = req.user?.id
    
    const { data: connection } = await supabase
      .from('instagram_connections')
      .select('connection_status, last_check, last_error')
      .eq('user_id', userId)
      .single()
    
    const statusMap: Record<string, any> = {
      instagram: { 
        status: connection?.connection_status || 'not_configured',
        last_check: connection?.last_check,
        error: connection?.last_error
      }
    }
    
    res.json({ 
      success: true, 
      data: statusMap 
    })
  } catch (error) {
    next(error)
  }
}
