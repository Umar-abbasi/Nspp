from odoo import api, fields, models


class NsppNotification(models.Model):
    _name = 'nspp.notification'
    _description = 'NSPP Notification'
    _order = 'create_date desc'
    _rec_name = 'message'

    sender_user_id = fields.Many2one('res.users', string='Sender', required=True)
    receiver_user_id = fields.Many2one('res.users', string='Receiver')
    receiver_group_id = fields.Many2one('res.groups', string='Receiver Group')
    message = fields.Html(required=True)
    is_read = fields.Boolean(default=False)
    res_model = fields.Char(string='Related Model')
    res_id = fields.Integer(string='Related Record')

    def action_mark_read(self):
        self.write({'is_read': True})

    def action_open_related(self):
        self.ensure_one()
        if not self.res_model or not self.res_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'res_model': self.res_model,
            'res_id': self.res_id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def notify(self, sender_user, message, receiver_user=None, receiver_group_xmlid=None, record=None):
        """Single notification helper replacing the old copy-pasted sendNotification() calls."""
        receiver_group = self.env.ref(receiver_group_xmlid, raise_if_not_found=False) if receiver_group_xmlid else False
        vals = {
            'sender_user_id': sender_user.id if sender_user else self.env.uid,
            'receiver_user_id': receiver_user.id if receiver_user else False,
            'receiver_group_id': receiver_group.id if receiver_group else False,
            'message': message,
        }
        if record:
            vals['res_model'] = record._name
            vals['res_id'] = record.id
        # sudo(): notify() is a cross-role helper (e.g. a portal faculty notifying NORIC/DSL) —
        # the sender legitimately may not have create rights on nspp.notification themselves.
        return self.sudo().create(vals)
