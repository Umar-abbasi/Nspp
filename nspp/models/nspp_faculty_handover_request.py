from odoo import fields, models


class NsppFacultyHandoverRequest(models.Model):
    _name = 'nspp.faculty.handover.request'
    _description = 'NSPP Advisee Handover Request'
    _order = 'create_date desc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    from_faculty_id = fields.Many2one('nspp.faculty', required=True, ondelete='cascade')
    to_faculty_id = fields.Many2one('nspp.faculty', required=True)
    reason = fields.Text()
    state = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], default='pending', required=True)

    def action_approve(self):
        """NORIC approves: reassigns the student's advisor to the receiving faculty."""
        for request in self:
            if request.state != 'pending':
                continue
            request.student_id.write({'advisor_id': request.to_faculty_id.id})
            request.write({'state': 'approved'})
            request.env['nspp.notification'].notify(
                sender_user=request.env.user,
                message='Your handover request for student %s to %s was approved.' % (
                    request.student_id.name, request.to_faculty_id.name),
                receiver_user=request.from_faculty_id.user_id or None,
            )

    def action_reject(self):
        for request in self:
            if request.state != 'pending':
                continue
            request.write({'state': 'rejected'})
            request.env['nspp.notification'].notify(
                sender_user=request.env.user,
                message='Your handover request for student %s to %s was rejected.' % (
                    request.student_id.name, request.to_faculty_id.name),
                receiver_user=request.from_faculty_id.user_id or None,
            )
