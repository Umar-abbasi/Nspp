from odoo import api, fields, models

NSPP_ROLE_GROUPS = [
    ('nspp.group_nspp_noric', 'NORIC'),
    ('nspp.group_nspp_dsl', 'DSL'),
    ('nspp.group_nspp_dou', 'DoU'),
    ('nspp.group_nspp_higher_authority', 'Higher Authority'),
    ('nspp.group_nspp_faculty', 'Faculty'),
    ('nspp.group_nspp_student', 'Student'),
    ('nspp.group_nspp_alumni', 'Alumni'),
    ('nspp.group_nspp_employer', 'Employer'),
]


class ResUsers(models.Model):
    _inherit = 'res.users'

    must_change_password = fields.Boolean(
        default=False,
        help='Set when a login was provisioned with a default (CNIC) password; '
             'cleared automatically once the user changes their own password.',
    )

    nspp_role = fields.Char(compute='_compute_nspp_role', string='NSPP Role(s)', store=False)

    def _compute_nspp_role(self):
        for user in self:
            roles = [label for xmlid, label in NSPP_ROLE_GROUPS if user.has_group(xmlid)]
            user.nspp_role = ', '.join(roles) or '-'

    @api.model
    def _nspp_role_group_ids(self):
        return [self.env.ref(xmlid).id for xmlid, _label in NSPP_ROLE_GROUPS]
