from odoo import fields, models


class NsppDepartment(models.Model):
    _name = 'nspp.department'
    _description = 'NSPP Department'
    _order = 'name'

    name = fields.Char(required=True)
    program_ids = fields.One2many('nspp.academic.program', 'department_id', string='Programs')
    active = fields.Boolean(default=True)


class NsppAcademicProgram(models.Model):
    _name = 'nspp.academic.program'
    _description = 'NSPP Academic Program'
    _order = 'name'

    name = fields.Char(required=True)
    department_id = fields.Many2one('nspp.department', required=True, ondelete='cascade')
    batch_ids = fields.One2many('nspp.program.batch', 'program_id', string='Batches')
    active = fields.Boolean(default=True)


class NsppProgramBatch(models.Model):
    _name = 'nspp.program.batch'
    _description = 'NSPP Program Batch'
    _order = 'name'

    name = fields.Char(required=True, help='e.g. "Fall 2022"')
    program_id = fields.Many2one('nspp.academic.program', required=True, ondelete='cascade')
    department_id = fields.Many2one(related='program_id.department_id', store=True)
    expected_graduation_year = fields.Char(string='Expected Graduation Year')
    active = fields.Boolean(default=True)
