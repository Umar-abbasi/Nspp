from odoo import api, fields, models


class NsppEmploymentMixin(models.AbstractModel):
    """Shared employment/domicile fields for nspp.student and nspp.alumni.

    Current students (state='student') are limited to Unemployed/Internship/Job in the
    portal UI; graduates (nspp.alumni, or a student with state='alumni') additionally get
    Self Business and Higher Education. The Selection itself stays one shared list —
    Odoo Selection fields can't vary per record — the narrower option set for current
    students is enforced by the portal template/JS, not the field definition.
    """
    _name = 'nspp.employment.mixin'
    _description = 'NSPP Employment & Domicile Fields'

    district_domicile_id = fields.Many2one('nspp.district', string='District of Domicile')

    employment_status = fields.Selection([
        ('unemployed', 'Unemployed / Job Seeking'),
        ('internship', 'Internship'),
        ('job', 'Job'),
        ('self_business', 'Self Business'),
        ('higher_education', 'Higher Education'),
    ], default='unemployed', required=True)
    # Binary placement flag for the Placement Report — everything but Unemployed counts
    # as "placed", regardless of which of the four employment types it is.
    is_placed = fields.Boolean(string='Placed', compute='_compute_is_placed', store=True)

    @api.depends('employment_status')
    def _compute_is_placed(self):
        for rec in self:
            rec.is_placed = rec.employment_status != 'unemployed'

    # Internship — self-reported by the student (company/designation/hours/tasks/dates).
    # Start/End dates are plain student input, same as Job below; "Currently Working"
    # is expressed via internship_progress ('in_progress' hides the end date).
    internship_type = fields.Selection([
        ('paid', 'Paid'),
        ('unpaid', 'Unpaid'),
    ], string='Internship Type')
    internship_company = fields.Char(string='Internship Company / Organization')
    internship_designation = fields.Char(string='Internship Designation / Role')
    internship_hours = fields.Float(string='Internship Hours (per week)')
    internship_tasks = fields.Text(string='Internship Tasks / Responsibilities')
    internship_progress = fields.Selection([
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ], string='Internship Progress')
    internship_start_date = fields.Date(string='Internship Start Date')
    internship_end_date = fields.Date(string='Internship End Date')

    # Job — sub-classification matching the Employment Module requirements (§9); the
    # broad "job" status is what drives HR-fields visibility, this narrows it further.
    # Dates/currently-working mirror the Internship fields above.
    job_type = fields.Selection([
        ('government', 'Government'),
        ('armed_forces', 'Armed Forces'),
        ('private_sector', 'Private Sector'),
        ('contract', 'Contract'),
        ('freelancing', 'Freelancing'),
        ('family_business', 'Family Business'),
        ('other', 'Other'),
    ], string='Job Type')
    job_company = fields.Char(string='Employer / Company Name')
    job_designation = fields.Char(string='Job Designation / Role')
    job_start_date = fields.Date(string='Job Start Date')
    job_end_date = fields.Date(string='Job End Date')
    job_is_current = fields.Boolean(string='Currently Working Here', default=True)

    # HR contact — collected for both Internship and Job
    hr_name = fields.Char(string='HR Name')
    hr_email = fields.Char(string='HR Email')
    hr_phone = fields.Char(string='HR Contact Number')

    # Self Business
    business_name = fields.Char(string='Business Name')
    business_email = fields.Char(string='Business Email')
    business_type = fields.Char(string='Business Type / Industry')
    business_address = fields.Char(string='Business Address')
    business_description = fields.Text(string='Business Description')

    # Higher Education — per Higher Education Module requirements (§10). The University
    # dropdown is the same NORIC-maintained nspp.institute list used for Education
    # History, filtered to that institute's region (Local/International) — see
    # higher_education_is_local. higher_education_institute stays as a free-text
    # fallback for a university NORIC hasn't added yet, same "Other" convention as
    # nspp.student.education's institute_id/institute_other pair.
    higher_education_is_local = fields.Selection([
        ('local', 'Local (Pakistan)'),
        ('international', 'International'),
    ], string='Local / International', default='local')
    higher_education_institute_id = fields.Many2one('nspp.institute', string='University')
    higher_education_institute = fields.Char(string='University (If Not Listed)')
    higher_education_email = fields.Char(string='University Email')
    higher_education_program = fields.Char(string='Program / Subject')
    higher_education_degree = fields.Selection([
        ('masters', 'Masters'),
        ('ms', 'MS'),
        ('mphil', 'MPhil'),
        ('phd', 'PhD'),
        ('other', 'Other'),
    ], string='Degree')
    higher_education_country = fields.Char(string='Country')
    higher_education_start_year = fields.Char(string='Start Year')
    higher_education_completion_year = fields.Char(string='Expected Completion Year')
    higher_education_status = fields.Selection([
        ('continuing', 'Continuing'),
        ('completed', 'Completed'),
        ('discontinued', 'Discontinued'),
    ], string='Status')
    higher_education_funding = fields.Selection([
        ('self', 'Self'),
        ('scholarship', 'Scholarship'),
        ('sponsored', 'Sponsored'),
        ('other', 'Other'),
    ], string='Funding')
    higher_education_funding_org = fields.Char(string='Scholarship / Funding Organization')

    # Any of these changing is what "the employment detail was saved" means for the
    # purpose of appending a Work Experience history row (nspp.student only — alumni
    # don't have a work_experience_ids of their own to snapshot into).
    _EMPLOYMENT_SNAPSHOT_FIELDS = {
        'employment_status',
        'internship_type', 'internship_company', 'internship_designation', 'internship_hours',
        'internship_tasks', 'internship_progress', 'internship_start_date', 'internship_end_date',
        'job_type', 'job_company', 'job_designation', 'job_start_date', 'job_end_date', 'job_is_current',
        'hr_name', 'hr_email', 'hr_phone',
        'business_name', 'business_email', 'business_type', 'business_address', 'business_description',
        'higher_education_is_local', 'higher_education_institute_id', 'higher_education_institute',
        'higher_education_email', 'higher_education_program', 'higher_education_degree',
        'higher_education_country', 'higher_education_start_year', 'higher_education_completion_year',
        'higher_education_status', 'higher_education_funding', 'higher_education_funding_org',
    }

    def write(self, vals):
        res = super().write(vals)
        if self._name == 'nspp.student' and self._EMPLOYMENT_SNAPSHOT_FIELDS & set(vals):
            self._snapshot_work_experience()
        return res

    def _snapshot_work_experience(self):
        """Append a new Work Experience history row capturing the current Employment
        Detail snapshot, instead of the student having to log it separately. Only the
        fields relevant to the active employment_status are carried over, matching the
        type-conditional grouping used on the Employment Details tab."""
        WorkExperience = self.env['nspp.student.work.experience'].sudo()
        for rec in self:
            if rec.employment_status == 'unemployed':
                continue
            vals = {'student_id': rec.id, 'entry_type': rec.employment_status}
            if rec.employment_status == 'internship':
                vals.update(
                    company_name=rec.internship_company,
                    designation=rec.internship_designation,
                    job_start=rec.internship_start_date,
                    job_end=rec.internship_end_date,
                    is_current=rec.internship_progress != 'completed',
                    internship_type=rec.internship_type,
                    internship_hours=rec.internship_hours,
                    internship_tasks=rec.internship_tasks,
                    internship_progress=rec.internship_progress,
                    hr_name=rec.hr_name, hr_email=rec.hr_email, hr_phone=rec.hr_phone,
                )
            elif rec.employment_status == 'job':
                vals.update(
                    company_name=rec.job_company,
                    designation=rec.job_designation,
                    job_start=rec.job_start_date,
                    job_end=rec.job_end_date,
                    is_current=rec.job_is_current,
                    job_type=rec.job_type,
                    hr_name=rec.hr_name, hr_email=rec.hr_email, hr_phone=rec.hr_phone,
                )
            elif rec.employment_status == 'self_business':
                vals.update(
                    company_name=rec.business_name,
                    designation=rec.business_type,
                    is_current=True,
                    business_email=rec.business_email,
                    business_type=rec.business_type,
                    business_address=rec.business_address,
                    business_description=rec.business_description,
                )
            elif rec.employment_status == 'higher_education':
                university_name = rec.higher_education_institute_id.name or rec.higher_education_institute
                vals.update(
                    company_name=university_name,
                    designation=rec.higher_education_program,
                    is_current=rec.higher_education_status == 'continuing',
                    higher_education_is_local=rec.higher_education_is_local,
                    higher_education_institute_id=rec.higher_education_institute_id.id,
                    higher_education_institute=rec.higher_education_institute,
                    higher_education_email=rec.higher_education_email,
                    higher_education_degree=rec.higher_education_degree,
                    higher_education_country=rec.higher_education_country,
                    higher_education_start_year=rec.higher_education_start_year,
                    higher_education_completion_year=rec.higher_education_completion_year,
                    higher_education_status=rec.higher_education_status,
                    higher_education_funding=rec.higher_education_funding,
                    higher_education_funding_org=rec.higher_education_funding_org,
                )
            if not vals.get('company_name'):
                # Not enough detail yet to log a meaningful history row (e.g. status was
                # just switched but the company/institute field hasn't been filled in).
                continue
            WorkExperience.create(vals)
