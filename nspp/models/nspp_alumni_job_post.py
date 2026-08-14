from odoo import fields, models


class NsppAlumniJobPost(models.Model):
    _name = 'nspp.alumni.job.post'
    _description = 'NSPP Alumni Job Referral'
    _order = 'create_date desc'

    alumni_id = fields.Many2one('nspp.alumni', required=True, ondelete='cascade')
    title = fields.Char(required=True)
    company_name = fields.Char(required=True)
    description = fields.Text()
    apply_link = fields.Char(string='Apply Link / Contact')
    active = fields.Boolean(default=True, help='Uncheck instead of deleting once the position is filled.')
