from odoo import fields, models


class NsppDouCommentWizard(models.TransientModel):
    _name = 'nspp.dou.comment.wizard'
    _description = 'DoU Comment on Employer Feedback'

    student_id = fields.Many2one('nspp.student', required=True)
    comment = fields.Text(required=True)

    def action_confirm(self):
        self.ensure_one()
        self.student_id.action_submit_comment(self.comment)
        return {'type': 'ir.actions.act_window_close'}
