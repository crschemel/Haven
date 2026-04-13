/**
 * Channel registry — maps channel type strings to handler instances.
 */

import { EmailChannel } from './channels/email-channel.js'
import { WebhookChannel } from './channels/webhook-channel.js'
import { FileChannel } from './channels/file-channel.js'
import { SmsChannel } from './channels/sms-channel.js'

const channels = {
  email: new EmailChannel(),
  webhook: new WebhookChannel(),
  file: new FileChannel(),
  sms: new SmsChannel()
}

export function getChannel(type) {
  return channels[type] || null
}

export function listChannels() {
  return Object.keys(channels)
}
