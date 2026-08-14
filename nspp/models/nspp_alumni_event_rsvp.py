from odoo import fields, models


class NsppAlumniEventRsvp(models.Model):
    _name = 'nspp.alumni.event.rsvp'
    _description = 'NSPP Alumni Event RSVP'
    _order = 'create_date desc'
    _sql_constraints = [
        ('alumni_session_unique', 'unique(alumni_id, session_id)', 'You have already RSVP\'d for this event.'),
    ]

    alumni_id = fields.Many2one('nspp.alumni', required=True, ondelete='cascade')
    session_id = fields.Many2one('nspp.session', required=True, ondelete='cascade')
