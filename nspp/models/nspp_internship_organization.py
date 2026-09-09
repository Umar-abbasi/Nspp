from odoo import fields, models


class NsppInternshipOrganization(models.Model):
    """Internship Organization Record — §6.2 of the NUTECH Placement & Alumni Portal
    requirements. Deliberately separate from nspp.employer: an employer is a registered
    NSPP hiring partner with its own portal login, while an internship host organization
    is just a directory entry NORIC maintains for placement records — it may or may not
    also be a registered employer."""
    _name = 'nspp.internship.organization'
    _description = 'NSPP Internship Organization'
    _order = 'name'

    name = fields.Char(string='Organization Name', required=True)
    org_type = fields.Char(string='Organization Type / Sector')
    industry = fields.Char(string='Industry / Domain')
    city = fields.Char()
    country = fields.Char()

    contact_person = fields.Char(string='Organization Contact Person')
    contact_designation = fields.Char()
    contact_email = fields.Char()
    contact_phone = fields.Char()

    supervisor_name = fields.Char(string='Internship Supervisor Name')
    supervisor_contact = fields.Char(string='Supervisor Contact Information')

    internship_ids = fields.One2many('nspp.internship', 'organization_id', string='Internships Hosted')
    students_placed_count = fields.Integer(compute='_compute_students_placed_count', string='Students Placed')

    def _compute_students_placed_count(self):
        for org in self:
            org.students_placed_count = len(org.internship_ids)
