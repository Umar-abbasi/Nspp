from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError


class NsppAlumni(models.Model):
    _name = 'nspp.alumni'
    _inherit = ['nspp.employment.mixin']
    _description = 'NSPP Alumni'
    _rec_name = 'name'

    user_id = fields.Many2one('res.users', string='User Account', ondelete='restrict')
    student_id = fields.Many2one('nspp.student', string='Originating Student', ondelete='set null')
    name = fields.Char(required=True)
    father_name = fields.Char(string="Father's Name")
    email = fields.Char()
    phone = fields.Char(string='Phone Number')
    address = fields.Char()
    dob = fields.Date(string='Date of Birth')
    image = fields.Image(max_width=1024, max_height=1024)
    hobbies = fields.Text(string='Hobbies')

    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ], string='Gender')

    nims_code = fields.Char(string='NIMS Code', help='Carried over from the NIMS code issued while a student; '
                                                       'doubles as the identity reference for alumni without a '
                                                       'linked student record.')
    cnic = fields.Char(string='CNIC')
    discipline_id = fields.Many2one('nspp.discipline', string='Discipline')
    batch_id = fields.Many2one('nspp.program.batch', string='Program Batch')
    program_id = fields.Many2one('nspp.academic.program', string='Program')
    department_id = fields.Many2one('nspp.department', string='Department')
    admission_year = fields.Char(string='Admission Year')
    city_of_residence = fields.Char(string='City of Current Residence')
    linkedin_url = fields.Char(string='LinkedIn')
    github_url = fields.Char(string='GitHub')

    employer_id = fields.Many2one('nspp.employer', string='Employer',
                                   help='Registered NSPP employer, set by NORIC/placement records.')
    current_company = fields.Char(string='Current Organization',
                                   help='Self-reported current employer when not a registered NSPP employer.')
    year_of_induction = fields.Char()
    designation = fields.Char()
    is_validated = fields.Boolean(string='Validated by NORIC')

    # Alumni Module — per NUTECH Placement & Alumni Portal requirements §8
    graduation_batch_number = fields.Char(string='Graduation Batch Number')
    graduation_year = fields.Char(string='Graduation Year')
    current_city = fields.Char(string='Current City')
    current_country = fields.Char(string='Current Country')

    is_mentor = fields.Boolean(string='Available as Mentor')
    mentor_specialization = fields.Char(string='Mentoring Areas', help='e.g. Web Development, Career Advice, Higher Studies')
    allow_contact = fields.Boolean(string='Allow Other Alumni/Students to Connect', default=True)

    career_ids = fields.One2many('nspp.alumni.career', 'alumni_id', string='Career Timeline')
    engagement_ids = fields.One2many('nspp.alumni.engagement', 'alumni_id', string='Give-Back Log')
    story_ids = fields.One2many('nspp.alumni.story', 'alumni_id', string='Success Stories')
    job_post_ids = fields.One2many('nspp.alumni.job.post', 'alumni_id', string='Job Referrals')

    def action_validate(self):
        """NORIC validates the alumnus's profile data."""
        self.write({'is_validated': True})
        for alumnus in self:
            self.env['nspp.audit.log'].log('validate', 'nspp.alumni', 'Validated alumnus %s' % alumnus.name)

    def action_reset_password(self):
        """NORIC resets an alumnus's portal password back to their NIMS Code."""
        self.ensure_one()
        if not self.env.user.has_group('nspp.group_nspp_noric'):
            raise AccessError(_('Only NORIC can reset an alumni login.'))
        if not self.user_id:
            raise UserError(_('This alumnus has no portal login to reset.'))
        if not self.nims_code:
            raise UserError(_("Record the alumnus's NIMS Code first — it is used as the reset password."))
        self.user_id.sudo().write({'password': self.nims_code, 'must_change_password': True})
        self.env['nspp.audit.log'].log('reset_password', 'nspp.alumni', 'Reset password for alumnus %s' % self.name)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Password Reset'),
                'message': _('New password for %s: %s') % (self.name, self.nims_code),
                'sticky': True,
            },
        }
