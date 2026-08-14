from odoo import fields, models


class NsppStudentMessage(models.Model):
    _name = 'nspp.student.message'
    _description = 'NSPP Student-Advisor Message'
    _order = 'create_date asc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    author_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    is_from_faculty = fields.Boolean(string='From Faculty')
    body = fields.Text(required=True)
