from odoo import fields, models


class NsppAlumniEngagement(models.Model):
    _name = 'nspp.alumni.engagement'
    _description = 'NSPP Alumni Give-Back Engagement Log'
    _order = 'date desc'

    alumni_id = fields.Many2one('nspp.alumni', required=True, ondelete='cascade')
    activity_type = fields.Selection([
        ('mentoring', 'Mentoring'),
        ('guest_lecture', 'Guest Lecture'),
        ('donation', 'Donation'),
        ('other', 'Other'),
    ], required=True)
    date = fields.Date(default=fields.Date.context_today)
    hours = fields.Float(string='Hours (if applicable)')
    amount = fields.Float(string='Amount (if donation)')
    description = fields.Text()
