from odoo import fields, models


class NsppStudentCertificate(models.Model):
    _name = 'nspp.student.certificate'
    _description = 'NSPP Student Certificate'
    _order = 'issue_date desc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    name = fields.Char(string='Certificate Title', required=True)
    issuing_organization = fields.Char()
    issue_date = fields.Date()
    expiry_date = fields.Date(string='Expiry Date')
    credential_url = fields.Char(string='Credential URL')
    certificate_file = fields.Binary(string='Certificate File', attachment=True)
    certificate_filename = fields.Char()
