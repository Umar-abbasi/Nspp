from odoo import fields, models
from odoo.tools import html2plaintext


class NsppProject(models.Model):
    _name = 'nspp.project'
    _inherit = ['website.seo.metadata']
    _description = 'NSPP Student Project'
    _rec_name = 'title'

    title = fields.Char(required=True)
    description = fields.Html(sanitize=True)

    # Many2many (not Many2one) so a group project (FYP) is exactly one record shared by
    # every team member, instead of one duplicate row per student — see relation table
    # 'nspp_project_student_rel', mirrored on nspp.student.project_ids.
    student_ids = fields.Many2many(
        'nspp.student', 'nspp_project_student_rel', 'project_id', 'student_id',
        string='Team Members', required=True)

    project_type = fields.Selection([
        ('fyp', 'Final Year Project'),
        ('semester', 'Semester Project'),
        ('personal', 'Personal Project'),
    ], default='personal', required=True)

    project_start = fields.Date()
    project_end = fields.Date()
    project_result = fields.Selection([
        ('excellent', 'Excellent'),
        ('good', 'Good'),
        ('satisfactory', 'Satisfactory'),
        ('poor', 'Poor'),
    ], string='Result')

    team_members = fields.Char(string='Team Members (Free Text)',
                                help='Legacy free-text field, kept for names of contributors without an NSPP account.')
    tools_used = fields.Char(string='Tools / Languages Used')
    abstract = fields.Html(sanitize=True)
    objectives = fields.Html(sanitize=True)
    methodologies = fields.Html(sanitize=True)
    outcomes = fields.Html(sanitize=True)
    link = fields.Char(string='Link')
    video_url = fields.Char(string='Video URL', help='YouTube/Vimeo/Drive link to a demo video.')
    banner_image = fields.Image(max_width=1920, max_height=1920)
    image_ids = fields.Many2many('ir.attachment', string='Gallery Images')

    published = fields.Boolean(default=False, help='Shown in the public project showcase, mirrors the old project.php gallery')
    view_count = fields.Integer(default=0, readonly=True)

    inquiry_ids = fields.One2many('nspp.project.inquiry', 'project_id', string='Employer Inquiries')

    def _default_website_meta(self):
        res = super()._default_website_meta()
        description = html2plaintext(self.description or '')[:160]
        res['default_title'] = self.title
        res['default_description'] = description
        res['default_opengraph']['og:title'] = self.title
        res['default_opengraph']['og:description'] = description
        res['default_opengraph']['og:type'] = 'website'
        if self.banner_image:
            res['default_opengraph']['og:image'] = '/web/image/nspp.project/%s/banner_image' % self.id
        return res
