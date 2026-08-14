from odoo import fields, models
from odoo.exceptions import UserError


class NsppBulkFacultyAssignWizard(models.TransientModel):
    _name = 'nspp.bulk.faculty.assign.wizard'
    _description = 'NORIC: Bulk Faculty Assignment'

    student_ids = fields.Many2many('nspp.student', string='Students', required=True)
    faculty_id = fields.Many2one('nspp.faculty', string='Assign Advisor', required=True)

    def action_confirm(self):
        self.ensure_one()
        if not self.student_ids:
            raise UserError('Select at least one student.')
        self.student_ids.write({'advisor_id': self.faculty_id.id})
        self.env['nspp.audit.log'].log(
            'bulk_assign', 'nspp.student',
            '%s students reassigned to advisor %s' % (len(self.student_ids), self.faculty_id.name))
        return {'type': 'ir.actions.act_window_close'}
