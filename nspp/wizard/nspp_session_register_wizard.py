from odoo import fields, models
from odoo.exceptions import UserError


class NsppSessionRegisterWizard(models.TransientModel):
    _name = 'nspp.session.register.wizard'
    _description = 'Register Student for a Session'

    student_id = fields.Many2one('nspp.student', required=True)
    session_id = fields.Many2one('nspp.session', required=True)
    message = fields.Text(string='Message to Student')

    def action_confirm(self):
        self.ensure_one()
        faculty = self.env['nspp.faculty'].search([('user_id', '=', self.env.uid)], limit=1)
        if not faculty:
            raise UserError('No faculty profile is linked to your user account.')
        faculty.action_register_session(self.student_id, self.session_id, message=self.message)
        return {'type': 'ir.actions.act_window_close'}
