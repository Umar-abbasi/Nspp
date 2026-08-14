from odoo import fields, models


class NsppAlumniStory(models.Model):
    _name = 'nspp.alumni.story'
    _description = 'NSPP Alumni Success Story'
    _order = 'create_date desc'

    alumni_id = fields.Many2one('nspp.alumni', required=True, ondelete='cascade')
    title = fields.Char(required=True)
    story = fields.Html(sanitize=True, required=True)
    published = fields.Boolean(
        default=False,
        help='Only NORIC can publish a story to the public alumni spotlight (alumni have no write '
             'access on this model — see ir.model.access.csv — so they cannot flip this themselves).')
