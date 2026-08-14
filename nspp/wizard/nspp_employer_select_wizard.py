from odoo import fields, models
from odoo.exceptions import UserError


class NsppEmployerSelectWizard(models.TransientModel):
    _name = 'nspp.employer.select.wizard'
    _description = 'Select Student for Interview'

    student_id = fields.Many2one('nspp.student', required=True)
    feedback = fields.Text()

    def action_confirm(self):
        self.ensure_one()
        employer = self.env['nspp.employer'].search([('user_id', '=', self.env.uid)], limit=1)
        if not employer:
            raise UserError('No employer profile is linked to your user account.')
        employer.action_select_student(self.student_id, feedback=self.feedback)
        return {'type': 'ir.actions.act_window_close'}
