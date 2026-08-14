from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError


class NsppFaculty(models.Model):
    _name = 'nspp.faculty'
    _description = 'NSPP Faculty'
    _rec_name = 'name'

    user_id = fields.Many2one('res.users', string='User Account', ondelete='restrict')
    name = fields.Char(required=True)
    email = fields.Char()
    phone = fields.Char(string='Phone Number')
    designation = fields.Char()
    department = fields.Char()
    image = fields.Image(max_width=1024, max_height=1024)
    employee_code = fields.Char(string='Employee Code')
    work_email = fields.Char(string='Work Email')
    qualification = fields.Char(string='Highest Qualification')
    specialization = fields.Char(string='Specialization')
    office_location = fields.Char(string='Office Location')
    joining_date = fields.Date(string='Joining Date')
    student_ids = fields.One2many('nspp.student', 'advisor_id', string='Advised Students')
    student_count = fields.Integer(compute='_compute_student_count')
    is_validated = fields.Boolean(string='Validated by NORIC')

    def _compute_student_count(self):
        for faculty in self:
            faculty.student_count = len(faculty.student_ids)

    def action_validate(self):
        """NORIC validates the faculty's profile data."""
        self.write({'is_validated': True})
        for faculty in self:
            self.env['nspp.audit.log'].log('validate', 'nspp.faculty', 'Validated faculty %s' % faculty.name)

    def unlink(self):
        for faculty in self:
            self.env['nspp.audit.log'].log('delete', 'nspp.faculty', 'Deleted faculty %s' % faculty.name)
        return super().unlink()

    def action_reset_password(self):
        """NORIC resets a faculty member's portal password back to their Employee Code."""
        self.ensure_one()
        if not self.env.user.has_group('nspp.group_nspp_noric'):
            raise AccessError(_('Only NORIC can reset a faculty login.'))
        if not self.user_id:
            raise UserError(_('This faculty member has no portal login to reset.'))
        if not self.employee_code:
            raise UserError(_("Record the faculty member's Employee Code first — it is used as the reset password."))
        self.user_id.sudo().write({'password': self.employee_code, 'must_change_password': True})
        self.env['nspp.audit.log'].log('reset_password', 'nspp.faculty', 'Reset password for faculty %s' % self.name)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Password Reset'),
                'message': _('New password for %s: %s') % (self.name, self.employee_code),
                'sticky': True,
            },
        }

    def action_register_session(self, student, session, message=''):
        """Faculty registers a student for a workshop/session
        (was update_db.php register_session, previously a CSV string append)."""
        self.ensure_one()
        registration = self.env['nspp.session.registration'].create({
            'student_id': student.id,
            'session_id': session.id,
            'faculty_id': self.id,
            'message': message,
        })
        text = 'Student %s has been registered for Session: %s' % (student.name, session.name)
        if message:
            text += '<br><strong>Faculty Message:</strong> %s' % message
        self.env['nspp.notification'].notify(
            sender_user=self.env.user, message=text,
            receiver_group_xmlid='nspp.group_nspp_noric', record=student,
        )
        self.env['nspp.notification'].notify(
            sender_user=self.env.user, message=text,
            receiver_group_xmlid='nspp.group_nspp_dsl', record=student,
        )
        return registration
