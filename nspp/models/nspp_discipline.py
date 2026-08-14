from odoo import fields, models


class NsppDiscipline(models.Model):
    _name = 'nspp.discipline'
    _description = 'NSPP Discipline'
    _order = 'name'

    name = fields.Char(required=True)
    category_ids = fields.One2many('nspp.category', 'discipline_id', string='Categories')
    active = fields.Boolean(default=True)


class NsppCategory(models.Model):
    _name = 'nspp.category'
    _description = 'NSPP Category'
    _order = 'name'

    name = fields.Char(required=True)
    discipline_id = fields.Many2one('nspp.discipline', required=True, ondelete='cascade')
    subcategory_ids = fields.One2many('nspp.subcategory', 'category_id', string='Subcategories')
    active = fields.Boolean(default=True)


class NsppSubcategory(models.Model):
    _name = 'nspp.subcategory'
    _description = 'NSPP Subcategory'
    _order = 'name'

    name = fields.Char(required=True)
    category_id = fields.Many2one('nspp.category', required=True, ondelete='cascade')
    discipline_id = fields.Many2one(related='category_id.discipline_id', store=True)
    active = fields.Boolean(default=True)
