from odoo import fields, models

from .nspp_student import RATING_SELECTION


class NsppInstitute(models.Model):
    _name = 'nspp.institute'
    _description = 'NSPP Institute'
    _order = 'name'

    name = fields.Char(required=True)
    # Drives which list an institute shows up in on the student/alumni Higher Education
    # field: Local (Pakistan) or International. NORIC maintains this list from
    # Configuration > Institutes so both dropdowns stay populated without code changes.
    region = fields.Selection([
        ('local', 'Local (Pakistan)'),
        ('international', 'International'),
    ], string='Region', default='local', required=True)
    country = fields.Char(string='Country', default='Pakistan')
    active = fields.Boolean(default=True)


class NsppDegreeType(models.Model):
    _name = 'nspp.degree.type'
    _description = 'NSPP Degree Type'
    _order = 'name'

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)


class NsppDistrict(models.Model):
    _name = 'nspp.district'
    _description = 'NSPP District of Domicile'
    _order = 'name'

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)


class NsppStudentEducation(models.Model):
    _name = 'nspp.student.education'
    _description = 'NSPP Student Education History'
    _order = 'start_date desc'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    institute_id = fields.Many2one('nspp.institute', string='Institute')
    institute_other = fields.Char(string='Institute (Other)')
    degree_type_id = fields.Many2one('nspp.degree.type', string='Degree Type')
    degree_type_other = fields.Char(string='Degree Type (Other)')
    discipline_id = fields.Many2one('nspp.discipline', string='Discipline')
    start_date = fields.Date()
    end_date = fields.Date()
    is_current = fields.Boolean(string='Currently Studying Here')

    def institute_name(self):
        self.ensure_one()
        return self.institute_id.name or self.institute_other or ''

    def degree_type_name(self):
        self.ensure_one()
        return self.degree_type_id.name or self.degree_type_other or ''


class NsppStudentSkill(models.Model):
    _name = 'nspp.student.skill'
    _description = 'NSPP Student Technical Skill'

    student_id = fields.Many2one('nspp.student', required=True, ondelete='cascade')
    name = fields.Char(string='Skill', required=True)
    level = fields.Selection(RATING_SELECTION, string='Proficiency')
