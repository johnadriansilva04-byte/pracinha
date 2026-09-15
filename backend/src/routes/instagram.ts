import { Router } from 'express'
import * as instagramController from '../controllers/instagramController'
import { authenticate } from '../middleware/auth'

const router = Router()

// All Instagram routes require authentication
router.use(authenticate)

// Connection endpoints
router.post('/connect', instagramController.connectInstagram)
router.post('/disconnect', instagramController.disconnectInstagram)
router.get('/status', instagramController.getConnectionStatus)

// Data endpoints
router.get('/metrics', instagramController.getMetrics)
router.get('/media', instagramController.getMedia)
router.get('/media/:mediaId/comments', instagramController.getComments)
router.get('/content/ranking', instagramController.getContentRanking)

// Comments endpoints
router.get('/comments', instagramController.getCommentsList)
router.post('/comments/reply', instagramController.replyToComment)
router.post('/comments/bot-respond', instagramController.botRespondToComment)
router.post('/comments/transfer-human', instagramController.transferCommentToHuman)

// Direct/Messaging endpoints
router.get('/direct/conversations', instagramController.getDirectConversations)
router.get('/direct/conversations/:conversationId/messages', instagramController.getDirectMessages)
router.post('/direct/send', instagramController.sendDirectMessage)
router.post('/direct/conversations/:conversationId/bot-takeover', instagramController.botTakeoverConversation)
router.post('/direct/conversations/:conversationId/human-takeover', instagramController.humanTakeoverConversation)
router.post('/direct/conversations/:conversationId/send-whatsapp', instagramController.sendWhatsAppLink)

// Leads endpoints
router.get('/leads', instagramController.getLeads)
router.post('/leads/:leadId/status', instagramController.updateLeadStatus)
router.post('/leads/:leadId/send-whatsapp', instagramController.sendLeadToWhatsApp)

// Diagnostics endpoints
router.get('/diagnostics', instagramController.getDiagnostics)
router.post('/diagnostics/generate', instagramController.generateDiagnostics)

// Automation endpoints
router.get('/automation/rules', instagramController.getAutomationRules)
router.post('/automation/rules', instagramController.createAutomationRule)
router.put('/automation/rules/:ruleId', instagramController.updateAutomationRule)
router.delete('/automation/rules/:ruleId', instagramController.deleteAutomationRule)
router.get('/bot/config', instagramController.getBotConfig)
router.post('/bot/config', instagramController.saveBotConfig)

// Alerts endpoints
router.get('/alerts', instagramController.getAlerts)
router.post('/alerts/:alertId/read', instagramController.markAlertAsRead)
router.post('/alerts/read-all', instagramController.markAllAlertsAsRead)
router.post('/alerts/:alertId/resolve', instagramController.resolveAlert)
router.post('/alerts/run-checks', instagramController.runAlertChecks)

export default router