import { Request, Response, NextFunction } from 'express'

export interface AuthRequest extends Request {
  user?: {
    id: string
    email: string
    name: string
  }
}

export function authenticate(req: AuthRequest, res: Response, next: NextFunction) {
  // Simplified auth - in production, verify JWT token
  const authHeader = req.headers.authorization
  
  if (!authHeader) {
    return res.status(401).json({
      success: false,
      error: 'Unauthorized'
    })
  }
  
  // For now, just pass through with a mock user
  // In production, verify JWT and set req.user
  req.user = {
    id: 'mock-user-id',
    email: 'user@example.com',
    name: 'Mock User'
  }
  
  next()
}
