import { Router } from 'express'
import authRoutes from './auth'
import integrationRoutes from './integrations'
import healthRoutes from './health'
import instagramRoutes from './instagram'

const router = Router()

router.use('/auth', authRoutes)
router.use('/integrations', integrationRoutes)
router.use('/health', healthRoutes)
router.use('/instagram', instagramRoutes)

export default router
