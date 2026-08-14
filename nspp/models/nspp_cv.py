from odoo import fields, models


class NsppStudentCv(models.Model):
    _name = 'nspp.student.cv'
    _description = 'NSPP Student CV'
    _rec_name = 'student_id'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    discipline_id = fields.Many2one('nspp.discipline')
    category_id = fields.Many2one('nspp.category')
    subcategory_id = fields.Many2one('nspp.subcategory')
    cv_file = fields.Binary(string='CV File', attachment=True)
    cv_filename = fields.Char()
    cv_image = fields.Image(max_width=1024, max_height=1024)
