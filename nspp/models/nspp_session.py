from odoo import api, fields, models

from .nspp_student import RATING_SELECTION


class NsppSession(models.Model):
    _name = 'nspp.session'
    _description = 'NSPP Workshop/Session'
    _rec_name = 'name'

    name = fields.Char(required=True)
    date = fields.Date()
    description = fields.Text()
    registration_ids = fields.One2many('nspp.session.registration', 'session_id', string='Registrations')
    is_alumni_event = fields.Boolean(string='Alumni Event', help='Shown on the alumni Events & Reunions page for RSVP.')
    alumni_rsvp_ids = fields.One2many('nspp.alumni.event.rsvp', 'session_id', string='Alumni RSVPs')


class NsppSessionRegistration(models.Model):
    _name = 'nspp.session.registration'
    _description = 'NSPP Session Registration'
    _rec_name = 'session_id'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    session_id = fields.Many2one('nspp.session', required=True, ondelete='cascade')
    faculty_id = fields.Many2one('nspp.faculty', string='Registered By')
    message = fields.Text(string='Faculty Message')

    feedback = fields.Html(string='Faculty Feedback', sanitize=True)
    feedback_rating = fields.Selection(RATING_SELECTION, string='Rating')
    feedback_date = fields.Datetime(string='Feedback Submitted On', readonly=True)
    has_feedback = fields.Boolean(compute='_compute_has_feedback', store=True)

    @api.depends('feedback')
    def _compute_has_feedback(self):
        for registration in self:
            registration.has_feedback = bool(registration.feedback)

    def write(self, vals):
        if vals.get('feedback'):
            vals['feedback_date'] = fields.Datetime.now()
        return super().write(vals)
