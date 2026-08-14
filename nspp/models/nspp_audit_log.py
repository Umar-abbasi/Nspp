from odoo import api, fields, models


class NsppAuditLog(models.Model):
    _name = 'nspp.audit.log'
    _description = 'NSPP Admin Action Audit Log'
    _order = 'create_date desc'
    _rec_name = 'summary'

    user_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.uid, readonly=True)
    action = fields.Char(required=True, readonly=True)
    model_name = fields.Char(required=True, readonly=True)
    summary = fields.Char(required=True, readonly=True)

    @api.model
    def log(self, action, model_name, summary):
        # sudo(): callers (e.g. faculty resetting nothing here, but student/faculty/alumni
        # action_reset_password) may not otherwise have create rights on this model — logging
        # itself must never be blockable by the actor's own permissions.
        self.sudo().create({'action': action, 'model_name': model_name, 'summary': summary})
