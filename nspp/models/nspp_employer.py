from odoo import fields, models


class NsppEmployer(models.Model):
    _name = 'nspp.employer'
    _description = 'NSPP Employer'
    _rec_name = 'company_name'

    user_id = fields.Many2one('res.users', string='User Account', ondelete='restrict')
    company_name = fields.Char(required=True)
    email = fields.Char()
    phone = fields.Char(string='Phone Number')
    image = fields.Image(max_width=1024, max_height=1024)
    category = fields.Char()
    field_of_business = fields.Char()
    introduction = fields.Text()
    products = fields.Text()
    recruitment_date = fields.Date()
    positions_offered = fields.Char()
    eligibility_criteria = fields.Text()
    address = fields.Char()

    stat_line_ids = fields.One2many('nspp.employer.stat.line', 'employer_id', string='Placement Stats')
    selected_student_ids = fields.One2many('nspp.student', 'employer_id', string='Selected Students')
    is_validated = fields.Boolean(string='Validated by NORIC')

    def action_validate(self):
        """NORIC validates the employer's profile data."""
        self.write({'is_validated': True})
        for employer in self:
            self.env['nspp.audit.log'].log('validate', 'nspp.employer', 'Validated employer %s' % employer.company_name)

    def unlink(self):
        for employer in self:
            self.env['nspp.audit.log'].log('delete', 'nspp.employer', 'Deleted employer %s' % employer.company_name)
        return super().unlink()

    def action_select_student(self, student, feedback=''):
        """Employer selects a student after interview
        (was update_db.php job_selection)."""
        self.ensure_one()
        student.sudo().write({
            'interview_status': 'successful',
            'feedback': feedback,
            'employer_id': self.id,
        })
        message = 'Employer %s has selected student %s for an Interview.' % (self.company_name, student.name)
        if feedback:
            message += '<br><strong>Employer feedback:</strong> %s' % feedback
        self.env['nspp.notification'].notify(
            sender_user=self.env.user, message=message,
            receiver_group_xmlid='nspp.group_nspp_noric', record=student,
        )


class NsppEmployerStatLine(models.Model):
    _name = 'nspp.employer.stat.line'
    _description = 'NSPP Employer Placement Statistic'

    employer_id = fields.Many2one('nspp.employer', required=True, ondelete='cascade')
    year = fields.Char(required=True)
    students_placed = fields.Integer(string='Students Placed')
