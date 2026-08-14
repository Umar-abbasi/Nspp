from odoo import fields, models

ROLE_GROUP_XMLID = {
    'student': 'nspp.group_nspp_student',
    'faculty': 'nspp.group_nspp_faculty',
    'employer': 'nspp.group_nspp_employer',
    'alumni': 'nspp.group_nspp_alumni',
    'dsl': 'nspp.group_nspp_dsl',
    'dou': 'nspp.group_nspp_dou',
    'higher_authority': 'nspp.group_nspp_higher_authority',
}


class NsppBroadcastWizard(models.TransientModel):
    _name = 'nspp.broadcast.wizard'
    _description = 'NORIC: Broadcast Announcement'

    role = fields.Selection([
        ('student', 'All Students'),
        ('faculty', 'All Faculty'),
        ('employer', 'All Employers'),
        ('alumni', 'All Alumni'),
        ('dsl', 'DSL'),
        ('dou', 'DoU'),
        ('higher_authority', 'Higher Authority'),
    ], required=True, default='student')
    message = fields.Text(required=True)

    def action_confirm(self):
        self.ensure_one()
        # A single notification with receiver_group_id broadcasts to every member of that
        # group at once — nspp.notification's own ir.rule already resolves group membership
        # per-viewer (receiver_group_id in user.all_group_ids.ids), no per-user fan-out needed.
        self.env['nspp.notification'].notify(
            sender_user=self.env.user,
            message=self.message,
            receiver_group_xmlid=ROLE_GROUP_XMLID[self.role],
        )
        self.env['nspp.audit.log'].log('broadcast', 'nspp.notification', 'Broadcast to %s' % self.role)
        return {'type': 'ir.actions.act_window_close'}
