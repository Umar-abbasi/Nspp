from odoo import api, fields, models


class NsppInternship(models.Model):
    """Internship Placement / Monitoring / Completion Record — §6.1, §6.3, §6.4 of the
    NUTECH Placement & Alumni Portal requirements. Combined into one model rather than
    three separate tables: the requirements document lists them as sub-sections of a
    single 'Internship Management Module', and in practice one internship attempt moves
    through placement → monitoring → completion as one continuously-updated record, not
    three linked rows. nspp.internship.organization stays its own model since that's a
    genuinely distinct, many-students-per-org entity."""
    _name = 'nspp.internship'
    _description = 'NSPP Internship Record'
    _order = 'create_date desc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    organization_id = fields.Many2one('nspp.internship.organization', string='Internship Organization')

    # §6.1 Placement
    preferred_city = fields.Char(string='Preferred Internship City')
    preferred_industry = fields.Char(string='Preferred Industry / Sector')
    start_date = fields.Date(string='Internship Start Date')
    expected_end_date = fields.Date()
    placement_status = fields.Selection([
        ('seeking', 'Seeking Placement'),
        ('applied', 'Applied'),
        ('interviewed', 'Interviewed'),
        ('placed', 'Placed'),
        ('not_placed', 'Not Placed'),
        ('self_arranged', 'Self-Arranged'),
    ], default='seeking', required=True)
    placement_source = fields.Selection([
        ('noric', 'NORIC'),
        ('university', 'University'),
        ('self', 'Self'),
        ('organization', 'Organization'),
    ], string='Placement Source')
    coordinator_id = fields.Many2one('nspp.faculty', string='NORIC / Department Coordinator')
    placement_remarks = fields.Text(string='Remarks')

    # §6.3 Monitoring
    actual_start_date = fields.Date()
    actual_completion_date = fields.Date()
    internship_status = fields.Selection([
        ('not_started', 'Not Started'),
        ('ongoing', 'Ongoing'),
        ('completed', 'Completed'),
        ('discontinued', 'Discontinued'),
    ], default='not_started', required=True)
    mid_internship_status = fields.Text(string='Mid-Internship Status')
    issues = fields.Text(string='Issues / Complaints / Intervention Required')
    noric_remarks = fields.Text(string='NORIC Remarks')
    coordinator_remarks = fields.Text(string='Department / Coordinator Remarks')

    # §6.4 Completion & Outcome
    completed = fields.Boolean(string='Internship Completed')
    completion_date = fields.Date()
    duration_days = fields.Integer(string='Duration (Days)', compute='_compute_duration_days', store=True)
    final_evaluation = fields.Char(string='Final Evaluation / Grade')
    student_feedback = fields.Text()
    organization_feedback = fields.Text(string='Organization / Employer Feedback')
    skills_acquired = fields.Text(string='Skills / Competencies Acquired')
    relevant_to_degree = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('partially', 'Partially'),
    ], string='Relevant to Degree?')
    employment_offered = fields.Boolean(string='Was the Student Offered Employment?')
    employment_offer_type = fields.Char(string='Employment Offer Type')
    offer_accepted = fields.Boolean(string='Offer Accepted?')
    post_internship_employer = fields.Char(string='Post-Internship Employment Organization')

    @api.depends('actual_start_date', 'actual_completion_date')
    def _compute_duration_days(self):
        for rec in self:
            if rec.actual_start_date and rec.actual_completion_date:
                rec.duration_days = (rec.actual_completion_date - rec.actual_start_date).days
            else:
                rec.duration_days = 0

    def action_submit_student_feedback(self, feedback):
        """The student's own ACL is read-only on this model — NORIC owns placement/monitoring/
        completion — so feedback is the one field a student may set, via this narrow sudo path
        (mirrors nspp.student.action_submit_comment's pattern for the same reason)."""
        self.ensure_one()
        self.sudo().write({'student_feedback': feedback})
