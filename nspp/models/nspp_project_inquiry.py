from odoo import fields, models


class NsppProjectInquiry(models.Model):
    _name = 'nspp.project.inquiry'
    _description = 'NSPP Public Project Inquiry'
    _order = 'create_date desc'

    project_id = fields.Many2one('nspp.project', required=True, ondelete='cascade')
    employer_id = fields.Many2one('nspp.employer', string='Employer Account',
                                   help='Set automatically when a logged-in employer sends the inquiry.')
    name = fields.Char(string='Contact Name', required=True)
    email = fields.Char(string='Contact Email', required=True)
    company = fields.Char(string='Company')
    message = fields.Text(required=True)
    state = fields.Selection([
        ('new', 'New'),
        ('closed', 'Closed'),
    ], default='new', required=True)
