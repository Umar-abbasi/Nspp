import uuid

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

RATING_SELECTION = [
    ('excellent', 'Excellent'),
    ('good', 'Good'),
    ('satisfactory', 'Satisfactory'),
    ('poor', 'Poor'),
]


class NsppStudent(models.Model):
    _name = 'nspp.student'
    _description = 'NSPP Student'
    _inherit = ['mail.thread']
    _rec_name = 'name'

    user_id = fields.Many2one('res.users', string='User Account', ondelete='restrict')
    name = fields.Char(required=True, tracking=True)
    father_name = fields.Char(string="Father's Name")
    cnic = fields.Char(string='CNIC')
    email = fields.Char()
    phone = fields.Char(string='Phone Number')
    address = fields.Char()
    dob = fields.Date(string='Date of Birth')
    image = fields.Image(max_width=1024, max_height=1024)
    nims_code = fields.Char(string='NIMS Code')
    linkedin_url = fields.Char(string='LinkedIn')
    github_url = fields.Char(string='GitHub')
    hobbies = fields.Text(string='Hobbies')
    cv_template = fields.Selection([
        ('classic', 'Classic'),
        ('modern', 'Modern'),
        ('minimal', 'Minimal'),
    ], default='classic', string='CV Template')

    discipline_id = fields.Many2one('nspp.discipline', string='Discipline')
    semester = fields.Char()
    cgpa = fields.Float(string='CGPA')
    employment_status = fields.Selection([
        ('unemployed', 'Unemployed'),
        ('employed', 'Employed'),
        ('self_employed', 'Self Employed'),
    ], default='unemployed')

    state = fields.Selection([
        ('student', 'Student'),
        ('alumni', 'Alumni'),
    ], default='student', required=True, tracking=True)

    advisor_id = fields.Many2one('nspp.faculty', string='Faculty Advisor')
    is_validated = fields.Boolean(string='Profile Validated', tracking=True)
    validation_note = fields.Text(
        string='Validation Note',
        help='NORIC/faculty feedback shown to the student on their profile page while validation is pending.')

    cv_public_token = fields.Char(copy=False, readonly=True, help='Token for the public, read-only CV share link.')
    cv_share_view_count = fields.Integer(default=0, readonly=True)
    cv_share_last_viewed = fields.Datetime(readonly=True)

    advisor_message_ids = fields.One2many('nspp.student.message', 'student_id', string='Advisor Messages')

    interview_status = fields.Selection([
        ('pending', 'Pending'),
        ('successful', 'Successful'),
    ], default='pending', tracking=True)
    feedback = fields.Text(string='Employer Feedback')
    employer_id = fields.Many2one('nspp.employer', string='Selected By Employer')
    dou_comment = fields.Text(string='DOU Comment')

    session_registration_ids = fields.One2many('nspp.session.registration', 'student_id', string='Session Registrations')
    project_ids = fields.Many2many(
        'nspp.project', 'nspp_project_student_rel', 'student_id', 'project_id', string='Projects')
    work_experience_ids = fields.One2many('nspp.student.work.experience', 'student_id', string='Work Experience')
    language_ids = fields.One2many('nspp.student.language', 'student_id', string='Languages')
    cv_ids = fields.One2many('nspp.student.cv', 'student_id', string='CVs')
    certificate_ids = fields.One2many('nspp.student.certificate', 'student_id', string='Certificates')
    education_ids = fields.One2many('nspp.student.education', 'student_id', string='Education History')
    skill_ids = fields.One2many('nspp.student.skill', 'student_id', string='Technical Skills')
    alumni_id = fields.One2many('nspp.alumni', 'student_id', string='Alumni Record')

    communication_skills = fields.Selection(RATING_SELECTION, string='Communication Skills')
    time_management = fields.Selection(RATING_SELECTION, string='Time Management')
    solution_mindset = fields.Selection(RATING_SELECTION, string='Solution Mindset')
    professionalism = fields.Selection(RATING_SELECTION, string='Professionalism')

    def action_validate(self):
        """Faculty validates the student's profile (was update_db.php std_id_validate)."""
        self.write({'is_validated': True})
        for student in self:
            self.env['nspp.audit.log'].log('validate', 'nspp.student', 'Validated student %s' % student.name)

    def unlink(self):
        for student in self:
            self.env['nspp.audit.log'].log('delete', 'nspp.student', 'Deleted student %s (NIMS: %s)' % (student.name, student.nims_code or ''))
        return super().unlink()

    def action_graduate(self):
        """DOU marks a student as graduated: flips state, creates the alumni record carrying
        over their identity data (NIMS code, CNIC, discipline, contact info, photo), and — when
        the student had a portal login — hands that same account over to the Alumni group so
        their existing NIMS-linked credentials keep working instead of needing a brand-new login
        (was update_db.php graduate_student: UPDATE students SET status='alumni' + INSERT INTO alumni)."""
        for student in self:
            if student.state == 'alumni':
                continue
            student.sudo().write({'state': 'alumni'})
            alumni = self.env['nspp.alumni'].sudo().create({
                'student_id': student.id,
                'name': student.name,
                'email': student.email,
                'phone': student.phone,
                'image': student.image,
                'nims_code': student.nims_code,
                'cnic': student.cnic,
                'discipline_id': student.discipline_id.id,
                'linkedin_url': student.linkedin_url,
                'employer_id': student.employer_id.id,
            })
            if student.user_id:
                group_student = self.env.ref('nspp.group_nspp_student')
                group_alumni = self.env.ref('nspp.group_nspp_alumni')
                student.user_id.sudo().write({'group_ids': [(3, group_student.id), (4, group_alumni.id)]})
                alumni.write({'user_id': student.user_id.id})
                student.write({'user_id': False})
            self.env['nspp.notification'].notify(
                sender_user=self.env.user,
                message='DOU has marked student %s (NIMS: %s) as Graduated!' % (student.name, student.nims_code or ''),
                receiver_group_xmlid='nspp.group_nspp_noric',
                record=student,
            )

    def action_reset_password(self):
        """NORIC resets a student's portal password back to their CNIC (same convention as
        nspp.create.login.wizard) and forces a change on next login."""
        self.ensure_one()
        if not self.env.user.has_group('nspp.group_nspp_noric'):
            raise AccessError(_('Only NORIC can reset a student login.'))
        if not self.user_id:
            raise UserError(_('This student has no portal login to reset.'))
        if not self.cnic:
            raise UserError(_("Record the student's CNIC first — it is used as the reset password."))
        self.user_id.sudo().write({'password': self.cnic, 'must_change_password': True})
        self.env['nspp.audit.log'].log('reset_password', 'nspp.student', 'Reset password for student %s' % self.name)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Password Reset'),
                'message': _('New password for %s: %s') % (self.name, self.cnic),
                'sticky': True,
            },
        }

    def action_get_or_create_cv_token(self):
        """Returns the public CV share token, generating one on first use."""
        self.ensure_one()
        if not self.cv_public_token:
            self.cv_public_token = uuid.uuid4().hex
        return self.cv_public_token

    def action_reset_cv_token(self):
        """Invalidates any previously shared CV link."""
        self.ensure_one()
        self.cv_public_token = uuid.uuid4().hex
        return self.cv_public_token

    def action_submit_comment(self, comment):
        """DOU comments on the employer's feedback (was update_db.php submit_comment)."""
        self.ensure_one()
        self.sudo().write({'dou_comment': comment})
        message = 'DOU commented on employer feedback for student %s: %s' % (self.name, comment)
        self.env['nspp.notification'].notify(
            sender_user=self.env.user, message=message,
            receiver_group_xmlid='nspp.group_nspp_noric', record=self,
        )
        if self.employer_id.user_id:
            self.env['nspp.notification'].notify(
                sender_user=self.env.user, message=message,
                receiver_user=self.employer_id.user_id, record=self,
            )


class NsppStudentWorkExperience(models.Model):
    _name = 'nspp.student.work.experience'
    _description = 'NSPP Student Work Experience'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    company_name = fields.Char(required=True)
    designation = fields.Char()
    description = fields.Html(sanitize=True)
    job_start = fields.Date(string='Start Date')
    job_end = fields.Date(string='End Date')
    is_current = fields.Boolean(string='Currently Working Here')


class NsppStudentLanguage(models.Model):
    _name = 'nspp.student.language'
    _description = 'NSPP Student Language'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    language = fields.Selection([
        ('english', 'English'),
        ('urdu', 'Urdu'),
        ('punjabi', 'Punjabi'),
        ('pushto', 'Pushto'),
    ], required=True)
    proficiency = fields.Selection([
        ('native', 'Native'),
        ('academic', 'Academic'),
        ('basic', 'Basic'),
    ], required=True)
