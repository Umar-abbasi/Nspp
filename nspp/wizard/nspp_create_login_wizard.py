from odoo import api, fields, models
from odoo.exceptions import UserError

ROLE_GROUP_XMLID = {
    'student': 'nspp.group_nspp_student',
    'faculty': 'nspp.group_nspp_faculty',
    'employer': 'nspp.group_nspp_employer',
    'alumni': 'nspp.group_nspp_alumni',
    'dsl': 'nspp.group_nspp_dsl',
    'dou': 'nspp.group_nspp_dou',
    'higher_authority': 'nspp.group_nspp_higher_authority',
    'noric': 'nspp.group_nspp_noric',
}


class NsppCreateLoginWizard(models.TransientModel):
    _name = 'nspp.create.login.wizard'
    _description = 'NORIC: Create Login For Role Profile (replaces the old two-step registration + role-table insert)'

    role = fields.Selection([
        ('student', 'Student'),
        ('faculty', 'Faculty'),
        ('employer', 'Employer'),
        ('alumni', 'Alumni'),
        ('dsl', 'DSL'),
        ('dou', 'DoU'),
        ('higher_authority', 'Higher Authority'),
        ('noric', 'NORIC'),
    ], required=True, default='student')

    login = fields.Char(string='Gmail / Login', help='Ignored for Faculty — their work email is used as the login instead.')
    name = fields.Char(required=True)

    student_id = fields.Many2one('nspp.student', string='Existing Student Profile',
                                  domain=[('user_id', '=', False)])
    faculty_id = fields.Many2one('nspp.faculty', string='Existing Faculty Profile',
                                  domain=[('user_id', '=', False)])
    employer_id = fields.Many2one('nspp.employer', string='Existing Employer Profile',
                                   domain=[('user_id', '=', False)])
    alumni_id = fields.Many2one('nspp.alumni', string='Existing Alumni Profile',
                                 domain=[('user_id', '=', False)])

    initial_password_hint = fields.Char(
        string='Initial Password Will Be', compute='_compute_initial_password_hint',
        help='Shown for confirmation only — set automatically from the profile, not editable here.')

    @api.depends('role', 'student_id', 'faculty_id', 'alumni_id')
    def _compute_initial_password_hint(self):
        for wiz in self:
            if wiz.role == 'student' and wiz.student_id:
                wiz.initial_password_hint = wiz.student_id.cnic or '(CNIC not recorded yet)'
            elif wiz.role == 'faculty' and wiz.faculty_id:
                wiz.initial_password_hint = wiz.faculty_id.employee_code or '(Employee Code not recorded yet)'
            elif wiz.role == 'alumni' and wiz.alumni_id:
                wiz.initial_password_hint = wiz.alumni_id.nims_code or '(NIMS Code not recorded yet)'
            else:
                wiz.initial_password_hint = ''

    # Selecting a profile fills in Name/Login from its own data so NORIC doesn't have to
    # retype what's already on file — still editable afterward if it needs correcting.
    @api.onchange('student_id')
    def _onchange_student_id(self):
        if self.student_id:
            self.name = self.student_id.name
            self.login = self.student_id.nims_code or self.login

    @api.onchange('faculty_id')
    def _onchange_faculty_id(self):
        if self.faculty_id:
            self.name = self.faculty_id.name
            self.login = self.faculty_id.work_email or self.faculty_id.email or self.login

    @api.onchange('alumni_id')
    def _onchange_alumni_id(self):
        if self.alumni_id:
            self.name = self.alumni_id.name
            self.login = self.alumni_id.email or self.login

    @api.onchange('employer_id')
    def _onchange_employer_id(self):
        if self.employer_id:
            self.name = self.employer_id.company_name
            self.login = self.employer_id.email or self.login

    def action_confirm(self):
        self.ensure_one()
        group_xmlid = ROLE_GROUP_XMLID[self.role]
        group = self.env.ref(group_xmlid)

        login = self.login

        if self.role == 'faculty':
            if not self.faculty_id:
                raise UserError('Select the existing faculty profile to attach this login to.')
            if not self.faculty_id.work_email:
                raise UserError('Record the faculty member\'s Work Email on their profile first — it is used as their portal login.')
            if not self.faculty_id.employee_code:
                raise UserError('Record the faculty member\'s Employee Code on their profile first — it is used as their initial portal password.')
            login = self.faculty_id.work_email
        elif not login:
            raise UserError('Enter a login.')

        user_vals = {
            'name': self.name,
            'login': login,
            'email': login,
            'group_ids': [(6, 0, [group.id])],
        }

        if self.role == 'student':
            if not self.student_id:
                raise UserError('Select the existing student profile to attach this login to.')
            if not self.student_id.nims_code:
                raise UserError('Record the student\'s Nutech ID on their profile first — it is used as their portal login.')
            if not self.student_id.cnic:
                raise UserError('Record the student\'s CNIC on their profile first — it is used as their initial portal password.')
            login = self.student_id.nims_code
            user_vals['login'] = login
            user_vals['email'] = self.student_id.email or False
            user_vals['password'] = self.student_id.cnic
            user_vals['must_change_password'] = True
        elif self.role == 'faculty':
            user_vals['password'] = self.faculty_id.employee_code
            user_vals['must_change_password'] = True
        elif self.role == 'alumni':
            if not self.alumni_id:
                raise UserError('Select the existing alumni profile to attach this login to.')
            if not self.alumni_id.nims_code:
                raise UserError('Record the alumnus\'s NIMS Code on their profile first — it is used as their initial portal password.')
            user_vals['password'] = self.alumni_id.nims_code
            user_vals['must_change_password'] = True

        user = self.env['res.users'].create(user_vals)

        if self.role == 'student':
            self.student_id.write({'user_id': user.id})
        elif self.role == 'faculty':
            self.faculty_id.write({'user_id': user.id})
        elif self.role == 'employer':
            if not self.employer_id:
                raise UserError('Select the existing employer profile to attach this login to.')
            self.employer_id.write({'user_id': user.id})
        elif self.role == 'alumni':
            if not self.alumni_id:
                raise UserError('Select the existing alumni profile to attach this login to.')
            self.alumni_id.write({'user_id': user.id})

        return {'type': 'ir.actions.act_window_close'}
