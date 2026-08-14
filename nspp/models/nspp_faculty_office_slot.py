from odoo import fields, models


class NsppFacultyOfficeSlot(models.Model):
    _name = 'nspp.faculty.office.slot'
    _description = 'NSPP Faculty Office Hour Slot'
    _order = 'date asc, start_time asc'

    faculty_id = fields.Many2one('nspp.faculty', required=True, ondelete='cascade')
    date = fields.Date(required=True)
    start_time = fields.Float(required=True, help='24h float, e.g. 14.5 = 2:30 PM')
    end_time = fields.Float(required=True)
    student_id = fields.Many2one('nspp.student', string='Booked By', ondelete='set null')
    note = fields.Char(string='Topic / Note')

    def action_cancel_booking(self):
        self.write({'student_id': False, 'note': False})
