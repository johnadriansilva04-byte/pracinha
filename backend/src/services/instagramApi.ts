import axios from 'axios'

export interface InstagramApiConfig {
  appId: string
  appSecret: string
  accessToken: string
  businessAccountId: string
}

export interface InstagramProfile {
  id: string
  username: string
  profile_picture_url: string
  follows_count: number
  followers_count: number
  media_count: number
  biography: string
  website: string
}

export interface InstagramMetrics {
  insights: {
    name: string
    period: string
    values: { value: number }[]
  }[]
}

export interface InstagramMedia {
  id: string
  caption: string
  media_type: string
  media_url: string
  permalink: string
  timestamp: string
  like_count: number
  comments_count: number
}

export interface InstagramComment {
  id: string
  text: string
  timestamp: string
  from: {
    username: string
    id: string
  }
}

class InstagramApiService {
  private config: InstagramApiConfig | null = null
  private baseUrl = 'https://graph.facebook.com/v18.0'

  configure(config: InstagramApiConfig) {
    this.config = config
  }

  private get isValid(): boolean {
    return !!this.config
  }

  private get authParams(): Record<string, string> {
    if (!this.config) {
      throw new Error('Instagram API not configured')
    }
    return {
      access_token: this.config.accessToken
    }
  }

  async getProfile(): Promise<InstagramProfile> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      fields: 'id,username,profile_picture_url,follows_count,followers_count,media_count,biography,website',
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${this.config!.businessAccountId}`,
      { params }
    )

    return response.data
  }

  async getMetrics(period: string = 'day'): Promise<InstagramMetrics> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      metric: 'impressions,reach,profile_views,website_clicks,get_directions_clicks,email_contacts,phone_call_clicks',
      period,
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${this.config!.businessAccountId}/insights`,
      { params }
    )

    return response.data
  }

  async getMedia(limit: number = 25): Promise<InstagramMedia[]> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      fields: 'id,caption,media_type,media_url,permalink,timestamp,like_count,comments_count',
      limit,
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${this.config!.businessAccountId}/media`,
      { params }
    )

    return response.data.data
  }

  async getMediaInsights(mediaId: string): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      metric: 'engagement,impressions,reach,saved',
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${mediaId}/insights`,
      { params }
    )

    return response.data
  }

  async getComments(mediaId: string): Promise<InstagramComment[]> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      fields: 'id,text,timestamp,from',
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${mediaId}/comments`,
      { params }
    )

    return response.data.data
  }

  async replyToComment(commentId: string, message: string): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      message,
      ...this.authParams
    }

    const response = await axios.post(
      `${this.baseUrl}/${commentId}/replies`,
      null,
      { params }
    )

    return response.data
  }

  async getDirectInbox(limit: number = 20): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      limit,
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/me/conversations`,
      { params }
    )

    return response.data
  }

  async getDirectMessages(conversationId: string): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      ...this.authParams
    }

    const response = await axios.get(
      `${this.baseUrl}/${conversationId}/messages`,
      { params }
    )

    return response.data
  }

  async sendDirectMessage(recipientId: string, text: string): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      recipient: {
        id: recipientId
      },
      message: {
        text
      },
      ...this.authParams
    }

    const response = await axios.post(
      `${this.baseUrl}/me/messages`,
      params
    )

    return response.data
  }

  async getLongLivedToken(shortLivedToken: string): Promise<any> {
    const params = {
      grant_type: 'ig_exchange_token',
      client_secret: this.config?.appSecret,
      access_token: shortLivedToken
    }

    const response = await axios.get(
      `${this.baseUrl}/oauth/access_token`,
      { params }
    )

    return response.data
  }

  async refreshAccessToken(): Promise<any> {
    if (!this.isValid) {
      throw new Error('Instagram API not configured')
    }

    const params = {
      grant_type: 'ig_refresh_token',
      access_token: this.config!.accessToken
    }

    const response = await axios.get(
      `${this.baseUrl}/refresh_access_token`,
      { params }
    )

    return response.data
  }

  async testConnection(): Promise<boolean> {
    try {
      await this.getProfile()
      return true
    } catch (error) {
      console.error('Instagram connection test failed:', error)
      return false
    }
  }
}

export const instagramApiService = new InstagramApiService()