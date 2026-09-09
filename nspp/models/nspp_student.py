import uuid

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

RATING_SELECTION = [
    ('excellent', 'Excellent'),
    ('good', 'Good'),
    ('satisfactory', 'Satisfactory'),
    ('poor', 'Poor'),
]


class NsppStudent(models.Model):
    _name = 'nspp.student'
    _description = 'NSPP Student'
    _inherit = ['mail.thread', 'nspp.employment.mixin']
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
    nims_code = fields.Char(string='Nutech ID')
    linkedin_url = fields.Char(string='LinkedIn')
    github_url = fields.Char(string='GitHub')
    hobbies = fields.Text(string='Hobbies')
    cv_template = fields.Selection([
        ('classic', 'Classic'),
        ('modern', 'Modern'),
        ('minimal', 'Minimal'),
        ('ats', 'ATS-Optimized'),
    ], default='classic', string='CV Template')

    discipline_id = fields.Many2one('nspp.discipline', string='Discipline')
    semester = fields.Integer()
    cgpa = fields.Float(string='CGPA')

    # Student Master Record — per NUTECH Placement & Alumni Portal requirements §5
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ], string='Gender')
    batch_id = fields.Many2one('nspp.program.batch', string='Program Batch')
    program_id = fields.Many2one('nspp.academic.program', related='batch_id.program_id', store=True, readonly=True)
    department_id = fields.Many2one('nspp.department', related='batch_id.program_id.department_id', store=True, readonly=True)
    admission_year = fields.Char(string='Admission Year')
    expected_graduation_year = fields.Char(related='batch_id.expected_graduation_year', store=True, readonly=True)
    city_of_residence = fields.Char(string='City of Current Residence')

    # Only required while still enrolled (state='student') and only for the Internship
    # status — see the constraint below. Alumni never need this (they're already graduated).
    internship_certificate = fields.Binary(string='Internship Certificate')
    internship_certificate_filename = fields.Char()
    internship_record_ids = fields.One2many('nspp.internship', 'student_id', string='Internship Records')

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

    @api.constrains('employment_status', 'internship_certificate', 'state', 'internship_progress')
    def _check_internship_certificate(self):
        for student in self:
            if student.state == 'student' and student.employment_status == 'internship' \
                    and student.internship_progress == 'completed' and not student.internship_certificate:
                raise ValidationError(_(
                    'Please upload your internship certificate before marking your internship as Completed.'))

    def action_open_new_internship(self):
        """NORIC records placement activity on a new nspp.internship for this student
        (§19 workflow: 'NORIC/authorized coordinator records placement activity')."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Register Internship',
            'res_model': 'nspp.internship',
            'view_mode': 'form',
            'target': 'current',
            'context': {'default_student_id': self.id},
        }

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
            if student.internship_progress != 'completed':
                raise UserError(_(
                    '%s cannot be marked as graduate yet: their internship must be Completed '
                    '(with certificate uploaded) first.') % student.name)
            student.sudo().write({'state': 'alumni'})
            alumni = self.env['nspp.alumni'].sudo().create({
                'student_id': student.id,
                'name': student.name,
                'father_name': student.father_name,
                'email': student.email,
                'phone': student.phone,
                'address': student.address,
                'dob': student.dob,
                'image': student.image,
                'hobbies': student.hobbies,
                'gender': student.gender,
                'nims_code': student.nims_code,
                'cnic': student.cnic,
                'discipline_id': student.discipline_id.id,
                'batch_id': student.batch_id.id,
                'program_id': student.program_id.id,
                'department_id': student.department_id.id,
                'admission_year': student.admission_year,
                'city_of_residence': student.city_of_residence,
                'linkedin_url': student.linkedin_url,
                'github_url': student.github_url,
                'employer_id': student.employer_id.id,
                # Carry over the shared employment/domicile fields so the alumni record
                # starts consistent with whatever was true at the moment of graduation.
                'district_domicile_id': student.district_domicile_id.id,
                'employment_status': student.employment_status,
                'internship_type': student.internship_type,
                'internship_company': student.internship_company,
                'internship_designation': student.internship_designation,
                'internship_hours': student.internship_hours,
                'internship_tasks': student.internship_tasks,
                'internship_progress': student.internship_progress,
                'internship_start_date': student.internship_start_date,
                'internship_end_date': student.internship_end_date,
                'job_type': student.job_type,
                'job_company': student.job_company,
                'job_designation': student.job_designation,
                'job_start_date': student.job_start_date,
                'job_end_date': student.job_end_date,
                'job_is_current': student.job_is_current,
                'hr_name': student.hr_name,
                'hr_email': student.hr_email,
                'hr_phone': student.hr_phone,
                'business_name': student.business_name,
                'business_email': student.business_email,
                'business_type': student.business_type,
                'business_address': student.business_address,
                'business_description': student.business_description,
                'higher_education_is_local': student.higher_education_is_local,
                'higher_education_institute_id': student.higher_education_institute_id.id,
                'higher_education_institute': student.higher_education_institute,
                'higher_education_email': student.higher_education_email,
                'higher_education_program': student.higher_education_program,
                'higher_education_degree': student.higher_education_degree,
                'higher_education_country': student.higher_education_country,
                'higher_education_start_year': student.higher_education_start_year,
                'higher_education_completion_year': student.higher_education_completion_year,
                'higher_education_status': student.higher_education_status,
                'higher_education_funding': student.higher_education_funding,
                'higher_education_funding_org': student.higher_education_funding_org,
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
    _order = 'job_start desc, id desc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')

    # Set automatically by nspp.employment.mixin._snapshot_work_experience() whenever the
    # student's Employment Detail is saved with a non-Unemployed status — one history row
    # per save, so the notebook shows what they were doing at each point in time. A blank
    # entry_type means a manually-added legacy row predating this feature.
    entry_type = fields.Selection([
        ('internship', 'Internship'),
        ('job', 'Job'),
        ('self_business', 'Self Business'),
        ('higher_education', 'Higher Education'),
    ], string='Type')

    company_name = fields.Char(string='Company / Institute / Business Name', required=True)
    designation = fields.Char(string='Designation / Role / Program')
    description = fields.Html(sanitize=True)
    job_start = fields.Date(string='Start Date')
    job_end = fields.Date(string='End Date')
    is_current = fields.Boolean(string='Currently Active')

    # Internship-specific
    internship_type = fields.Selection([('paid', 'Paid'), ('unpaid', 'Unpaid')], string='Internship Type')
    internship_hours = fields.Float(string='Internship Hours (per week)')
    internship_tasks = fields.Text(string='Internship Tasks / Responsibilities')
    internship_progress = fields.Selection([
        ('in_progress', 'In Progress'), ('completed', 'Completed'),
    ], string='Internship Progress')

    # Job-specific
    job_type = fields.Selection([
        ('government', 'Government'), ('armed_forces', 'Armed Forces'), ('private_sector', 'Private Sector'),
        ('contract', 'Contract'), ('freelancing', 'Freelancing'), ('family_business', 'Family Business'),
        ('other', 'Other'),
    ], string='Job Type')

    # HR contact — Internship / Job
    hr_name = fields.Char(string='HR Name')
    hr_email = fields.Char(string='HR Email')
    hr_phone = fields.Char(string='HR Contact Number')

    # Self Business-specific
    business_email = fields.Char(string='Business Email')
    business_type = fields.Char(string='Business Type / Industry')
    business_address = fields.Char(string='Business Address')
    business_description = fields.Text(string='Business Description')

    # Higher Education-specific
    higher_education_is_local = fields.Selection([
        ('local', 'Local (Pakistan)'), ('international', 'International'),
    ], string='Local / International')
    higher_education_institute_id = fields.Many2one('nspp.institute', string='University (Local)')
    higher_education_institute = fields.Char(string='University Name (International)')
    higher_education_email = fields.Char(string='University Email')
    higher_education_degree = fields.Selection([
        ('masters', 'Masters'), ('ms', 'MS'), ('mphil', 'MPhil'), ('phd', 'PhD'), ('other', 'Other'),
    ], string='Degree')
    higher_education_country = fields.Char(string='Country')
    higher_education_start_year = fields.Char(string='Start Year')
    higher_education_completion_year = fields.Char(string='Expected Completion Year')
    higher_education_status = fields.Selection([
        ('continuing', 'Continuing'), ('completed', 'Completed'), ('discontinued', 'Discontinued'),
    ], string='Status')
    higher_education_funding = fields.Selection([
        ('self', 'Self'), ('scholarship', 'Scholarship'), ('sponsored', 'Sponsored'), ('other', 'Other'),
    ], string='Funding')
    higher_education_funding_org = fields.Char(string='Scholarship / Funding Organization')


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
