import { supabase } from '../db'
import { instagramApiService } from './instagramApi'

interface SyncResult {
  success: boolean
  metrics?: any
  media?: any
  comments?: any
  error?: string
}

class InstagramSyncService {
  async syncConnection(connectionId: string): Promise<SyncResult> {
    try {
      // Get connection details
      const { data: connection, error } = await supabase
        .from('instagram_connections')
        .select('*')
        .eq('id', connectionId)
        .single()

      if (error || !connection) {
        throw new Error('Connection not found')
      }

      if (connection.connection_status !== 'connected') {
        throw new Error('Connection not active')
      }

      // Configure API service
      instagramApiService.configure({
        appId: connection.app_id,
        appSecret: connection.app_secret,
        businessAccountId: connection.business_account_id,
        accessToken: connection.access_token
      })

      // Sync profile and metrics
      const profile = await instagramApiService.getProfile()
      const metrics = await instagramApiService.getMetrics('day')
      const media = await instagramApiService.getMedia(25)

      // Store metrics
      const today = new Date().toISOString().split('T')[0]
      
      const metricData = {
        connection_id: connection.id,
        metric_date: today,
        followers: profile.followers_count,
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

      // Parse metrics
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

      await supabase
        .from('instagram_metrics')
        .upsert(metricData, {
          onConflict: 'connection_id,metric_date'
        })

      // Store media
      for (const item of media) {
        const mediaData = {
          connection_id: connection.id,
          instagram_id: item.id,
          content_type: item.media_type.toUpperCase(),
          media_url: item.media_url,
          caption: item.caption,
          timestamp: item.timestamp,
          likes_count: item.like_count,
          comments_count: item.comments_count,
          permalink: item.permalink
        }

        await supabase
          .from('instagram_content')
          .upsert(mediaData, {
            onConflict: 'instagram_id'
          })

        // Get detailed insights for each media
        try {
          const insights = await instagramApiService.getMediaInsights(item.id)
          
          const engagement = insights.data.find((i: any) => i.name === 'engagement')
          const impressions = insights.data.find((i: any) => i.name === 'impressions')
          const reach = insights.data.find((i: any) => i.name === 'reach')
          const saves = insights.data.find((i: any) => i.name === 'saved')

          await supabase
            .from('instagram_content')
            .update({
              engagement_rate: engagement?.values[0]?.value || 0,
              impressions: impressions?.values[0]?.value || 0,
              reach: reach?.values[0]?.value || 0,
              saves_count: saves?.values[0]?.value || 0
            })
            .eq('instagram_id', item.id)
        } catch (insightError) {
          console.error('Error getting media insights:', insightError)
        }
      }

      // Update connection sync time
      await supabase
        .from('instagram_connections')
        .update({
          last_sync: new Date().toISOString(),
          connection_status: 'connected'
        })
        .eq('id', connection.id)

      return {
        success: true,
        metrics: metricData,
        media: media
      }
    } catch (error) {
      console.error('Sync error:', error)
      
      // Update connection with error
      await supabase
        .from('instagram_connections')
        .update({
          connection_status: 'error',
          last_error: error instanceof Error ? error.message : 'Unknown error',
          updated_at: new Date().toISOString()
        })
        .eq('id', connectionId)

      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  }

  async syncComments(connectionId: string): Promise<SyncResult> {
    try {
      // Get connection
      const { data: connection, error } = await supabase
        .from('instagram_connections')
        .select('*')
        .eq('id', connectionId)
        .single()

      if (error || !connection) {
        throw new Error('Connection not found')
      }

      // Configure API service
      instagramApiService.configure({
        appId: connection.app_id,
        appSecret: connection.app_secret,
        businessAccountId: connection.business_account_id,
        accessToken: connection.access_token
      })

      // Get recent media
      const { data: media } = await supabase
        .from('instagram_content')
        .select('instagram_id')
        .eq('connection_id', connectionId)
        .order('timestamp', { ascending: false })
        .limit(10)

      if (!media || media.length === 0) {
        return { success: true, comments: [] }
      }

      // Get comments for each media
      const allComments = []
      for (const item of media) {
        try {
          const comments = await instagramApiService.getComments(item.instagram_id)
          
          for (const comment of comments) {
            const commentData = {
              connection_id: connectionId,
              content_id: item.instagram_id,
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

            allComments.push(comment)
          }
        } catch (commentError) {
          console.error('Error getting comments for media:', item.instagram_id, commentError)
        }
      }

      return {
        success: true,
        comments: allComments
      }
    } catch (error) {
      console.error('Sync comments error:', error)
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  }

  async syncAllConnections(): Promise<void> {
    try {
      // Get all active connections
      const { data: connections, error } = await supabase
        .from('instagram_connections')
        .select('*')
        .eq('connection_status', 'connected')

      if (error || !connections || connections.length === 0) {
        console.log('No active connections to sync')
        return
      }

      console.log(`Syncing ${connections.length} connections...`)

      for (const connection of connections) {
        console.log(`Syncing connection: ${connection.username}`)
        await this.syncConnection(connection.id)
        await this.syncComments(connection.id)
      }

      console.log('Sync completed')
    } catch (error) {
      console.error('Sync all connections error:', error)
    }
  }
}

export const instagramSyncService = new InstagramSyncService()