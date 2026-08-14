from odoo import fields, models


class NsppAlumniCareer(models.Model):
    _name = 'nspp.alumni.career'
    _description = 'NSPP Alumni Career Timeline Entry'
    _order = 'start_date desc'

    alumni_id = fields.Many2one('nspp.alumni', required=True, ondelete='cascade')
    company_name = fields.Char(required=True)
    designation = fields.Char()
    start_date = fields.Date()
    end_date = fields.Date()
    is_current = fields.Boolean(string='Current Position')
    description = fields.Text()
