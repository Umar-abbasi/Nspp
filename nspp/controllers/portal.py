import base64
import csv
import io
import urllib.parse

import werkzeug.exceptions

from odoo import _, fields, http
from odoo.exceptions import MissingError, ValidationError
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager


class NsppCustomerPortal(CustomerPortal):

    # ------------------------------------------------------------------
    # Password-change nudge
    # ------------------------------------------------------------------
    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        values['nspp_must_change_password'] = request.env.user.must_change_password
        role = self._get_portal_role()
        values['portal_role'] = role
        values['alumni_job_seeking'] = role == 'alumni' and self._alumni_job_seeking()
        values['notification_unread_count'] = (
            request.env['nspp.notification'].search_count([('is_read', '=', False)]) if role else 0
        )
        ICP = request.env['ir.config_parameter'].sudo()
        values['profile_deadline_date'] = ICP.get_param('nspp.profile_deadline_date')
        values['profile_deadline_message'] = ICP.get_param('nspp.profile_deadline_message')
        return values

    def _profile_completeness(self, student):
        """Rough 0-100 score used to nudge students toward a stronger CV."""
        checks = [
            bool(student.image),
            bool(student.phone and student.address),
            bool(student.discipline_id and student.cgpa),
            bool(student.education_ids),
            bool(student.work_experience_ids),
            bool(student.project_ids),
            bool(student.skill_ids),
            bool(student.language_ids),
            bool(student.certificate_ids),
            bool(student.hobbies),
        ]
        return round(100 * sum(checks) / len(checks))

    def _get_portal_role(self):
        user = request.env.user
        if user.has_group('nspp.group_nspp_faculty'):
            return 'faculty'
        if user.has_group('nspp.group_nspp_alumni'):
            return 'alumni'
        if user.has_group('nspp.group_nspp_student'):
            return 'student'
        return False

    def _alumni_job_seeking(self):
        """An alumnus who is still unemployed keeps using the student CV-builder / job-application
        flow against their original nspp.student record instead of a duplicated alumni version.
        Requires a linked student record (that's what the CV builder actually reads from) —
        standalone alumni with no student_id always fall through to the plain alumni profile,
        regardless of their own employment_status."""
        alumni = request.env['nspp.alumni'].search([('user_id', '=', request.env.uid)], limit=1)
        return bool(alumni.student_id) and alumni.employment_status == 'unemployed'

    def _update_password(self, old, new1, new2):
        result = super()._update_password(old, new1, new2)
        if result.get('success'):
            request.env.user.sudo().write({'must_change_password': False})
        return result

    # ------------------------------------------------------------------
    # Home: no separate dashboard, students land straight on their profile
    # ------------------------------------------------------------------
    @http.route(['/my', '/my/home'], type='http', auth='user', website=True)
    def home(self, **kw):
        role = self._get_portal_role()
        if role == 'faculty':
            return request.redirect('/my/faculty/profile')
        if role == 'alumni':
            # Still job-hunting alumni land on the familiar CV-builder profile instead of the
            # slimmer alumni profile page — that's where they'd expect to manage their CV.
            if self._alumni_job_seeking():
                return request.redirect('/my/profile')
            return request.redirect('/my/alumni/profile')
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _get_current_student(self):
        student = request.env['nspp.student'].search([('user_id', '=', request.env.uid)], limit=1)
        if not student and self._get_portal_role() == 'alumni':
            # Graduation moves the login to the alumni record and clears student.user_id, so an
            # alumnus reusing the CV builder is resolved via their originating student record.
            alumni = request.env['nspp.alumni'].search([('user_id', '=', request.env.uid)], limit=1)
            student = alumni.student_id
        if not student:
            raise MissingError(_("No student profile is linked to your account."))
        return student

    def _get_current_faculty(self):
        faculty = request.env['nspp.faculty'].search([('user_id', '=', request.env.uid)], limit=1)
        if not faculty:
            raise MissingError(_("No faculty profile is linked to your account."))
        return faculty

    def _get_current_alumni(self):
        alumni = request.env['nspp.alumni'].search([('user_id', '=', request.env.uid)], limit=1)
        if not alumni:
            raise MissingError(_("No alumni profile is linked to your account."))
        return alumni

    def _faculty_guard(self):
        """Portal pages under /my/faculty/* are faculty-only. A student (or anyone else)
        following a stale/wrong link gets bounced to their own home instead of a raw
        Odoo access-denied page."""
        if self._get_portal_role() != 'faculty':
            return request.redirect('/my')
        return None

    def _alumni_guard(self):
        """Portal pages under /my/alumni/profile are alumni-only, mirroring _faculty_guard."""
        if self._get_portal_role() != 'alumni':
            return request.redirect('/my')
        return None

    # ------------------------------------------------------------------
    # Profile
    # ------------------------------------------------------------------
    @http.route('/my/profile', type='http', auth='user', website=True)
    def nspp_profile(self, employment_error=False, **kw):
        role = self._get_portal_role()
        if role == 'faculty':
            return request.redirect('/my/faculty/profile')
        if role == 'alumni' and not self._alumni_job_seeking():
            return request.redirect('/my/alumni/profile')
        student = self._get_current_student()
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_profile',
            'student': student,
            'disciplines': request.env['nspp.discipline'].sudo().search([]),
            'institutes': request.env['nspp.institute'].sudo().search([]),
            'degree_types': request.env['nspp.degree.type'].sudo().search([]),
            'districts': request.env['nspp.district'].sudo().search([]),
            'languages': dict(request.env['nspp.student.language']._fields['language'].selection),
            'proficiencies': dict(request.env['nspp.student.language']._fields['proficiency'].selection),
            'ratings': dict(request.env['nspp.student']._fields['communication_skills'].selection),
            'results': dict(request.env['nspp.project']._fields['project_result'].selection),
            'interview_statuses': dict(student._fields['interview_status'].selection),
            'profile_completeness': self._profile_completeness(student),
            'advisor': student.advisor_id,
            'activity_logs': student.message_ids.sorted('date', reverse=True)[:15],
            'today': fields.Date.today(),
            'employment_error': bool(employment_error),
        })
        return request.render('nspp.portal_my_profile', values)

    @http.route('/my/profile/update', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_update(self, **post):
        student = self._get_current_student()
        # Several distinct forms across the profile tabs all post here, each carrying
        # only its own subset of fields — only write keys actually submitted, otherwise
        # e.g. saving Hobbies would blank out Name/CNIC/etc. from the other tabs.
        simple_fields = [
            'name', 'father_name', 'cnic', 'phone', 'address', 'linkedin_url',
            'github_url', 'hobbies', 'employment_status',
            'communication_skills', 'time_management', 'solution_mindset', 'professionalism',
            'internship_type', 'internship_company', 'internship_designation', 'internship_tasks',
            'internship_progress', 'hr_name', 'hr_email', 'hr_phone',
            'job_type', 'job_company', 'job_designation',
            'business_name', 'business_email', 'business_type', 'business_address', 'business_description',
            'higher_education_is_local', 'higher_education_institute', 'higher_education_email',
            'higher_education_program', 'higher_education_degree', 'higher_education_country',
            'higher_education_start_year', 'higher_education_completion_year',
            'higher_education_status', 'higher_education_funding', 'higher_education_funding_org',
        ]
        vals = {f: post.get(f) for f in simple_fields if f in post}
        if 'dob' in post:
            vals['dob'] = post.get('dob') or False
        if 'internship_start_date' in post:
            vals['internship_start_date'] = post.get('internship_start_date') or False
        if 'internship_end_date' in post:
            vals['internship_end_date'] = post.get('internship_end_date') or False
        if 'job_start_date' in post:
            vals['job_start_date'] = post.get('job_start_date') or False
        if 'job_is_current_submitted' in post:
            is_current = bool(post.get('job_is_current'))
            vals['job_is_current'] = is_current
            vals['job_end_date'] = False if is_current else (post.get('job_end_date') or False)
        elif 'job_end_date' in post:
            vals['job_end_date'] = post.get('job_end_date') or False
        if 'higher_education_institute_id' in post:
            vals['higher_education_institute_id'] = int(post['higher_education_institute_id']) if post.get('higher_education_institute_id') else False
        if 'semester' in post:
            vals['semester'] = int(post['semester']) if post.get('semester', '').isdigit() else False
        if 'discipline_id' in post:
            vals['discipline_id'] = int(post['discipline_id']) if post.get('discipline_id') else False
        if 'district_domicile_id' in post:
            vals['district_domicile_id'] = int(post['district_domicile_id']) if post.get('district_domicile_id') else False
        if 'cgpa' in post:
            vals['cgpa'] = float(post['cgpa']) if post.get('cgpa') else 0.0
        if 'internship_hours' in post:
            vals['internship_hours'] = float(post['internship_hours']) if post.get('internship_hours') else 0.0
        image_file = request.httprequest.files.get('image')
        if image_file and image_file.filename:
            vals['image'] = base64.b64encode(image_file.read())
        cert_file = request.httprequest.files.get('internship_certificate')
        if cert_file and cert_file.filename:
            vals['internship_certificate'] = base64.b64encode(cert_file.read())
            vals['internship_certificate_filename'] = cert_file.filename
        if vals:
            try:
                student.write(vals)
            except ValidationError:
                # Internship status saved without a certificate — nspp.student's own
                # constraint blocks it; bounce back with a banner instead of a raw error page.
                return request.redirect('/my/profile?employment_error=1#tab-work')
        return request.redirect('/my/profile')

    @http.route('/my/profile/internship/<int:internship_id>/feedback', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_internship_feedback(self, internship_id, **post):
        student = self._get_current_student()
        internship = request.env['nspp.internship'].browse(internship_id)
        if internship.student_id == student:
            internship.action_submit_student_feedback(post.get('feedback', ''))
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Languages
    # ------------------------------------------------------------------
    @http.route('/my/profile/language/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_language_add(self, **post):
        student = self._get_current_student()
        if post.get('language') and post.get('proficiency'):
            request.env['nspp.student.language'].create({
                'student_id': student.id,
                'language': post['language'],
                'proficiency': post['proficiency'],
            })
        return request.redirect('/my/profile')

    @http.route('/my/profile/language/<int:language_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_language_delete(self, language_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.language'].browse(language_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Work experience
    # ------------------------------------------------------------------
    @http.route('/my/profile/work/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_work_add(self, **post):
        student = self._get_current_student()
        if post.get('company_name'):
            is_current = bool(post.get('is_current'))
            request.env['nspp.student.work.experience'].create({
                'student_id': student.id,
                'company_name': post.get('company_name'),
                'designation': post.get('designation'),
                'description': post.get('description'),
                'job_start': post.get('job_start') or False,
                'job_end': False if is_current else (post.get('job_end') or False),
                'is_current': is_current,
            })
        return request.redirect('/my/profile')

    @http.route('/my/profile/work/<int:work_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_work_delete(self, work_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.work.experience'].browse(work_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Education history
    # ------------------------------------------------------------------
    @http.route('/my/profile/education/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_education_add(self, **post):
        student = self._get_current_student()
        is_current = bool(post.get('is_current'))
        vals = {
            'student_id': student.id,
            'institute_id': int(post['institute_id']) if post.get('institute_id') else False,
            'institute_other': post.get('institute_other'),
            'degree_type_id': int(post['degree_type_id']) if post.get('degree_type_id') else False,
            'degree_type_other': post.get('degree_type_other'),
            'discipline_id': int(post['discipline_id']) if post.get('discipline_id') else False,
            'start_date': post.get('start_date') or False,
            'end_date': False if is_current else (post.get('end_date') or False),
            'is_current': is_current,
        }
        if vals['institute_id'] or vals['institute_other'] or vals['degree_type_id'] or vals['degree_type_other']:
            request.env['nspp.student.education'].create(vals)
        return request.redirect('/my/profile')

    @http.route('/my/profile/education/<int:education_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_education_delete(self, education_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.education'].browse(education_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Technical skills
    # ------------------------------------------------------------------
    @http.route('/my/profile/skill/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_skill_add(self, **post):
        student = self._get_current_student()
        if post.get('name'):
            request.env['nspp.student.skill'].create({
                'student_id': student.id,
                'name': post.get('name'),
                'level': post.get('level') or False,
            })
        return request.redirect('/my/profile')

    @http.route('/my/profile/skill/<int:skill_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_skill_delete(self, skill_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.skill'].browse(skill_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Certificates
    # ------------------------------------------------------------------
    @http.route('/my/profile/certificate/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_certificate_add(self, **post):
        student = self._get_current_student()
        if post.get('name'):
            vals = {
                'student_id': student.id,
                'name': post.get('name'),
                'issuing_organization': post.get('issuing_organization'),
                'issue_date': post.get('issue_date') or False,
                'expiry_date': post.get('expiry_date') or False,
                'credential_url': post.get('credential_url'),
            }
            cert_file = request.httprequest.files.get('certificate_file')
            if cert_file and cert_file.filename:
                vals['certificate_file'] = base64.b64encode(cert_file.read())
                vals['certificate_filename'] = cert_file.filename
            request.env['nspp.student.certificate'].create(vals)
        return request.redirect('/my/profile')

    @http.route('/my/profile/certificate/<int:certificate_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_certificate_delete(self, certificate_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.certificate'].browse(certificate_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/profile')

    # ------------------------------------------------------------------
    # Projects (now a tab on the profile page, not a standalone section)
    # ------------------------------------------------------------------
    def _project_vals_from_post(self, post):
        return {
            'title': post.get('title'),
            'description': post.get('description'),
            'project_type': post.get('project_type') or 'personal',
            'project_start': post.get('project_start') or False,
            'project_end': post.get('project_end') or False,
            'project_result': post.get('project_result') or False,
            'team_members': post.get('team_members'),
            'tools_used': post.get('tools_used'),
            'abstract': post.get('abstract'),
            'objectives': post.get('objectives'),
            'methodologies': post.get('methodologies'),
            'outcomes': post.get('outcomes'),
            'link': post.get('link'),
            'video_url': post.get('video_url'),
            'published': bool(post.get('published')),
        }

    @http.route('/my/profile/project/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_project_add(self, **post):
        student = self._get_current_student()
        if post.get('title'):
            vals = self._project_vals_from_post(post)
            vals['student_ids'] = [(4, student.id)]
            request.env['nspp.project'].create(vals)
        return request.redirect('/my/profile#tab-projects')

    @http.route('/my/profile/project/<int:project_id>/update', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_project_update(self, project_id, **post):
        student = self._get_current_student()
        project = request.env['nspp.project'].browse(project_id)
        if student in project.student_ids and post.get('title'):
            project.write(self._project_vals_from_post(post))
        return request.redirect('/my/profile#tab-projects')

    @http.route('/my/profile/project/<int:project_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_project_delete(self, project_id, **post):
        student = self._get_current_student()
        project = request.env['nspp.project'].browse(project_id)
        if student in project.student_ids:
            project.unlink()
        return request.redirect('/my/profile#tab-projects')

    # ------------------------------------------------------------------
    # Project teammates (FYP/Semester group members)
    # ------------------------------------------------------------------
    @http.route('/my/profile/project/<int:project_id>/teammate/add', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_project_teammate_add(self, project_id, **post):
        student = self._get_current_student()
        project = request.env['nspp.project'].browse(project_id)
        nims_code = (post.get('nims_code') or '').strip()
        if student in project.student_ids and nims_code:
            # sudo(): the current student otherwise has no ACL to browse an arbitrary
            # classmate's record; lookup is scoped to an exact NIMS-code match only.
            teammate = request.env['nspp.student'].sudo().search([('nims_code', '=', nims_code)], limit=1)
            if teammate:
                project.write({'student_ids': [(4, teammate.id)]})
        return request.redirect('/my/profile#tab-projects')

    @http.route('/my/profile/project/<int:project_id>/teammate/<int:teammate_id>/remove', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_project_teammate_remove(self, project_id, teammate_id, **post):
        student = self._get_current_student()
        project = request.env['nspp.project'].browse(project_id)
        if student in project.student_ids and len(project.student_ids) > 1:
            project.write({'student_ids': [(3, teammate_id)]})
        return request.redirect('/my/profile#tab-projects')

    # ------------------------------------------------------------------
    # My CV: on-screen preview + PDF download, choice of 3 templates
    # ------------------------------------------------------------------
    @http.route('/my/cv', type='http', auth='user', website=True)
    def nspp_cv(self, **kw):
        if self._get_portal_role() == 'alumni' and not self._alumni_job_seeking():
            return request.redirect('/my/alumni/profile')
        student = self._get_current_student()
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_cv',
            'student': student,
        })
        return request.render('nspp.portal_my_cv', values)

    @http.route('/my/cv/template', type='http', auth='user', website=True, methods=['POST'])
    def nspp_cv_template(self, **post):
        student = self._get_current_student()
        template = post.get('cv_template')
        if template in ('classic', 'modern', 'minimal'):
            student.write({'cv_template': template})
        return request.redirect('/my/cv')

    # ------------------------------------------------------------------
    # Faculty profile
    # ------------------------------------------------------------------
    @http.route('/my/faculty/profile', type='http', auth='user', website=True)
    def nspp_faculty_profile(self, search='', validated='all', **kw):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        students = faculty.student_ids
        if search:
            students = students.filtered(lambda s: search.lower() in (s.name or '').lower())
        if validated == 'validated':
            students = students.filtered('is_validated')
        elif validated == 'pending':
            students = students.filtered(lambda s: not s.is_validated)
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_faculty_profile',
            'faculty': faculty,
            'advisee_search': search,
            'advisee_validated_filter': validated,
            'advisees': students,
            # Sessions are created/managed by NORIC; faculty just pick one to register a student into.
            'all_sessions': request.env['nspp.session'].sudo().search([]),
            'office_slots': request.env['nspp.faculty.office.slot'].search(
                [('faculty_id', '=', faculty.id)], order='date asc, start_time asc'),
            'handover_requests': request.env['nspp.faculty.handover.request'].search(
                [('from_faculty_id', '=', faculty.id)], order='create_date desc'),
            'other_faculty': request.env['nspp.faculty'].sudo().search([('id', '!=', faculty.id)], order='name'),
        })
        return request.render('nspp.portal_faculty_profile', values)

    @http.route('/my/faculty/student/<int:student_id>/validate', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_student_validate(self, student_id, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        student = request.env['nspp.student'].browse(student_id)
        if student in faculty.student_ids:
            student.action_validate()
        return request.redirect('/my/faculty/profile#tab-fstudents')

    @http.route('/my/faculty/students/export.csv', type='http', auth='user', website=True)
    def nspp_faculty_students_export(self, **kw):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['Name', 'NIMS Code', 'Discipline', 'Semester', 'Validated', 'Employment Status', 'Interview Status'])
        for student in faculty.student_ids:
            writer.writerow([
                student.name, student.nims_code, student.discipline_id.name or '', student.semester,
                'Yes' if student.is_validated else 'No', student.employment_status, student.interview_status,
            ])
        return request.make_response(buffer.getvalue(), headers=[
            ('Content-Type', 'text/csv'),
            ('Content-Disposition', 'attachment; filename="%s-advisees.csv"' % (faculty.name or 'faculty')),
        ])

    @http.route('/my/faculty/profile/update', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_profile_update(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        vals = {
            'name': post.get('name'),
            'phone': post.get('phone'),
            'work_email': post.get('work_email'),
            'employee_code': post.get('employee_code'),
            'designation': post.get('designation'),
            'department': post.get('department'),
            'qualification': post.get('qualification'),
            'specialization': post.get('specialization'),
            'office_location': post.get('office_location'),
            'joining_date': post.get('joining_date') or False,
        }
        image_file = request.httprequest.files.get('image')
        if image_file and image_file.filename:
            vals['image'] = base64.b64encode(image_file.read())
        faculty.write(vals)
        return request.redirect('/my/faculty/profile')

    @http.route('/my/faculty/session/register', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_session_register(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        student = request.env['nspp.student'].browse(int(post['student_id'])) if post.get('student_id') else None
        session = request.env['nspp.session'].sudo().browse(int(post['session_id'])) if post.get('session_id') else None
        if student and session and student in faculty.student_ids:
            faculty.action_register_session(student, session, message=post.get('message', ''))
        return request.redirect('/my/faculty/profile')

    @http.route('/my/faculty/session/bulk-register', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_session_bulk_register(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        session = request.env['nspp.session'].sudo().browse(int(post['session_id'])) if post.get('session_id') else None
        student_ids = request.httprequest.form.getlist('student_ids')
        if session and student_ids:
            students = request.env['nspp.student'].browse([int(i) for i in student_ids])
            for student in students:
                if student in faculty.student_ids:
                    faculty.action_register_session(student, session, message=post.get('message', ''))
        return request.redirect('/my/faculty/profile#tab-fstudents')

    @http.route('/my/faculty/announce', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_announce(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        message = post.get('message')
        if message:
            for student in faculty.student_ids:
                if student.user_id:
                    request.env['nspp.notification'].notify(
                        sender_user=request.env.user, message=message,
                        receiver_user=student.user_id, record=student,
                    )
        return request.redirect('/my/faculty/profile#tab-fstudents')

    # ------------------------------------------------------------------
    # Faculty dashboard: same KPIs as NORIC's, scoped to this faculty's advisees
    # ------------------------------------------------------------------
    @http.route('/my/faculty/dashboard', type='http', auth='user', website=True)
    def nspp_faculty_dashboard(self, **kw):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        students = faculty.student_ids
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_faculty_dashboard',
            'faculty': faculty,
            'total_advisees': len(students),
            'validated_count': len(students.filtered('is_validated')),
            'pending_count': len(students.filtered(lambda s: not s.is_validated)),
            'job_count': len(students.filtered(lambda s: s.employment_status == 'job')),
            'internship_count': len(students.filtered(lambda s: s.employment_status == 'internship')),
            'unemployed_count': len(students.filtered(lambda s: s.employment_status == 'unemployed')),
            'self_business_count': len(students.filtered(lambda s: s.employment_status == 'self_business')),
            'higher_education_count': len(students.filtered(lambda s: s.employment_status == 'higher_education')),
            'interview_successful_count': len(students.filtered(lambda s: s.interview_status == 'successful')),
        })
        return request.render('nspp.portal_faculty_dashboard', values)

    # ------------------------------------------------------------------
    # Faculty office hours (create/manage slots)
    # ------------------------------------------------------------------
    @http.route('/my/faculty/office-hours/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_office_slot_add(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        if post.get('date') and post.get('start_time') and post.get('end_time'):
            request.env['nspp.faculty.office.slot'].create({
                'faculty_id': faculty.id,
                'date': post['date'],
                'start_time': float(post['start_time']),
                'end_time': float(post['end_time']),
            })
        return request.redirect('/my/faculty/profile#tab-officehours')

    @http.route('/my/faculty/office-hours/<int:slot_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_office_slot_delete(self, slot_id, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        slot = request.env['nspp.faculty.office.slot'].browse(slot_id)
        if slot.faculty_id == faculty:
            slot.unlink()
        return request.redirect('/my/faculty/profile#tab-officehours')

    # ------------------------------------------------------------------
    # Student side of office hours: view/book their own advisor's slots
    # ------------------------------------------------------------------
    @http.route('/my/office-hours', type='http', auth='user', website=True)
    def nspp_student_office_hours(self, **kw):
        if self._get_portal_role() == 'faculty':
            return request.redirect('/my/faculty/profile#tab-officehours')
        student = self._get_current_student()
        slots = request.env['nspp.faculty.office.slot'].search(
            [('faculty_id', '=', student.advisor_id.id)], order='date asc, start_time asc'
        ) if student.advisor_id else request.env['nspp.faculty.office.slot']
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_office_hours',
            'student': student,
            'slots': slots,
        })
        return request.render('nspp.portal_office_hours', values)

    @http.route('/my/office-hours/<int:slot_id>/book', type='http', auth='user', website=True, methods=['POST'])
    def nspp_office_hours_book(self, slot_id, **post):
        student = self._get_current_student()
        slot = request.env['nspp.faculty.office.slot'].browse(slot_id)
        if slot.faculty_id == student.advisor_id and not slot.student_id:
            slot.write({'student_id': student.id, 'note': post.get('note')})
        return request.redirect('/my/office-hours')

    @http.route('/my/office-hours/<int:slot_id>/cancel', type='http', auth='user', website=True, methods=['POST'])
    def nspp_office_hours_cancel(self, slot_id, **post):
        student = self._get_current_student()
        slot = request.env['nspp.faculty.office.slot'].browse(slot_id)
        if slot.student_id == student:
            slot.action_cancel_booking()
        return request.redirect('/my/office-hours')

    # ------------------------------------------------------------------
    # Advisee handover requests
    # ------------------------------------------------------------------
    @http.route('/my/faculty/handover/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_handover_add(self, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        student = request.env['nspp.student'].browse(int(post['student_id'])) if post.get('student_id') else None
        to_faculty = request.env['nspp.faculty'].sudo().browse(int(post['to_faculty_id'])) if post.get('to_faculty_id') else None
        if student and to_faculty and student in faculty.student_ids:
            request.env['nspp.faculty.handover.request'].create({
                'student_id': student.id,
                'from_faculty_id': faculty.id,
                'to_faculty_id': to_faculty.id,
                'reason': post.get('reason'),
            })
        return request.redirect('/my/faculty/profile#tab-fstudents')

    @http.route('/my/faculty/sessions', type='http', auth='user', website=True)
    def nspp_faculty_sessions(self, search='', filter='all', **kw):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        # Feedback is per student registered to a session, not per session as a whole
        # (one session can have many students, each needs their own feedback).
        domain = [('faculty_id', '=', faculty.id)]
        if search:
            domain.append(('session_id.name', 'ilike', search))
        if filter == 'has_feedback':
            domain.append(('has_feedback', '=', True))
        elif filter == 'awaiting_feedback':
            domain.append(('has_feedback', '=', False))
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_faculty_sessions',
            'faculty': faculty,
            # sudo(): ownership of the registration is already enforced by the faculty_id
            # domain above; without this, rendering reg.student_id.name can 403 if NORIC
            # has since reassigned that student to a different advisor (the record rule on
            # nspp.student only allows the *current* advisor to read it, but a faculty
            # should still see their own historical registrations regardless).
            'registrations': request.env['nspp.session.registration'].sudo().search(domain, order='create_date desc'),
            'search': search,
            'filter': filter,
        })
        return request.render('nspp.portal_faculty_sessions', values)

    @http.route('/my/faculty/registration/<int:registration_id>/feedback', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_registration_feedback(self, registration_id, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        registration = request.env['nspp.session.registration'].browse(registration_id)
        if registration.faculty_id == faculty:
            registration.write({
                'feedback': post.get('feedback'),
                'feedback_rating': post.get('feedback_rating') or False,
            })
        return request.redirect('/my/faculty/sessions')

    # ------------------------------------------------------------------
    # Alumni directory
    # ------------------------------------------------------------------
    @http.route('/my/alumni', type='http', auth='user', website=True)
    def nspp_alumni(self, search='', discipline_id='', batch='', page=1, **kw):
        # Off by default: the NUTECH Placement & Alumni Portal requirements (§11) say a
        # directory "should not be enabled unless separately approved and designed with
        # explicit consent." NORIC turns it on via Settings > Technical > System Parameters,
        # key 'nspp.alumni_directory_enabled' = True.
        if not request.env['ir.config_parameter'].sudo().get_param('nspp.alumni_directory_enabled'):
            values = self._prepare_portal_layout_values()
            values['page_name'] = 'nspp_alumni'
            return request.render('nspp.portal_alumni_directory_disabled', values)

        # Read-only directory: sudo() because filtering/displaying the employer name
        # requires traversing to nspp.employer, which students otherwise have no access to.
        Alumni = request.env['nspp.alumni'].sudo()
        domain = []
        if search:
            domain += ['|', ('name', 'ilike', search), ('employer_id.company_name', 'ilike', search)]
        if discipline_id:
            domain.append(('discipline_id', '=', int(discipline_id)))
        if batch:
            domain.append(('year_of_induction', '=', batch))
        total = Alumni.search_count(domain)
        page = int(page)
        step = 20
        pager = portal_pager(url='/my/alumni', url_args={'search': search, 'discipline_id': discipline_id, 'batch': batch},
                              total=total, page=page, step=step)
        alumni = Alumni.search(domain, limit=step, offset=pager['offset'], order='year_of_induction desc, name')
        batches = Alumni.read_group([('year_of_induction', '!=', False)], ['year_of_induction'], ['year_of_induction'])
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_alumni',
            'alumni_records': alumni,
            'pager': pager,
            'search': search,
            'discipline_id': discipline_id,
            'batch': batch,
            'batches': [(b['year_of_induction'], b['year_of_induction_count']) for b in batches],
            'directory_disciplines': request.env['nspp.discipline'].sudo().search([]),
            'spotlight_stories': request.env['nspp.alumni.story'].sudo().search(
                [('published', '=', True)], order='create_date desc', limit=6),
        })
        return request.render('nspp.portal_my_alumni', values)

    # ------------------------------------------------------------------
    # Alumni profile (self-service)
    # ------------------------------------------------------------------
    @http.route('/my/alumni/profile', type='http', auth='user', website=True)
    def nspp_alumni_profile(self, **kw):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_alumni_profile',
            'alumni': alumni,
            'districts': request.env['nspp.district'].sudo().search([]),
            'institutes': request.env['nspp.institute'].sudo().search([]),
        })
        return request.render('nspp.portal_alumni_profile', values)

    @http.route('/my/alumni/profile/update', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_profile_update(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        vals = {
            'name': post.get('name'),
            'phone': post.get('phone'),
            'designation': post.get('designation'),
            'year_of_induction': post.get('year_of_induction'),
            'linkedin_url': post.get('linkedin_url'),
            'current_company': post.get('current_company'),
            'is_mentor': bool(post.get('is_mentor')),
            'mentor_specialization': post.get('mentor_specialization'),
            'allow_contact': bool(post.get('allow_contact')),
        }
        if 'district_domicile_id' in post:
            vals['district_domicile_id'] = int(post['district_domicile_id']) if post.get('district_domicile_id') else False
        image_file = request.httprequest.files.get('image')
        if image_file and image_file.filename:
            vals['image'] = base64.b64encode(image_file.read())
        alumni.write(vals)
        return request.redirect('/my/alumni/profile')

    # ------------------------------------------------------------------
    # Alumni: career timeline
    # ------------------------------------------------------------------
    @http.route('/my/alumni/career/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_career_add(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        if post.get('company_name'):
            is_current = bool(post.get('is_current'))
            request.env['nspp.alumni.career'].create({
                'alumni_id': alumni.id,
                'company_name': post.get('company_name'),
                'designation': post.get('designation'),
                'description': post.get('description'),
                'start_date': post.get('start_date') or False,
                'end_date': False if is_current else (post.get('end_date') or False),
                'is_current': is_current,
            })
        return request.redirect('/my/alumni/profile#tab-career')

    @http.route('/my/alumni/career/<int:career_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_career_delete(self, career_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        line = request.env['nspp.alumni.career'].browse(career_id)
        if line.alumni_id == alumni:
            line.unlink()
        return request.redirect('/my/alumni/profile#tab-career')

    # ------------------------------------------------------------------
    # Alumni: give-back engagement log
    # ------------------------------------------------------------------
    @http.route('/my/alumni/engagement/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_engagement_add(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        if post.get('activity_type'):
            request.env['nspp.alumni.engagement'].create({
                'alumni_id': alumni.id,
                'activity_type': post['activity_type'],
                'date': post.get('date') or fields.Date.today(),
                'hours': float(post['hours']) if post.get('hours') else 0.0,
                'amount': float(post['amount']) if post.get('amount') else 0.0,
                'description': post.get('description'),
            })
        return request.redirect('/my/alumni/profile#tab-giveback')

    @http.route('/my/alumni/engagement/<int:engagement_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_engagement_delete(self, engagement_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        line = request.env['nspp.alumni.engagement'].browse(engagement_id)
        if line.alumni_id == alumni:
            line.unlink()
        return request.redirect('/my/alumni/profile#tab-giveback')

    # ------------------------------------------------------------------
    # Alumni: success stories (submitted by alumni, published only by NORIC)
    # ------------------------------------------------------------------
    @http.route('/my/alumni/story/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_story_add(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        if post.get('title') and post.get('story'):
            request.env['nspp.alumni.story'].create({
                'alumni_id': alumni.id,
                'title': post['title'],
                'story': post['story'],
            })
        return request.redirect('/my/alumni/profile#tab-stories')

    @http.route('/my/alumni/story/<int:story_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_story_delete(self, story_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        line = request.env['nspp.alumni.story'].browse(story_id)
        if line.alumni_id == alumni:
            line.unlink()
        return request.redirect('/my/alumni/profile#tab-stories')

    # ------------------------------------------------------------------
    # Alumni job referral board (browsable by student/alumni/faculty)
    # ------------------------------------------------------------------
    @http.route('/my/jobs', type='http', auth='user', website=True)
    def nspp_jobs(self, search='', page=1, **kw):
        # sudo(): same pattern as the other directories — browsing is open to any portal
        # role, only the posting alumnus has write access (enforced by ir.rule below).
        JobPost = request.env['nspp.alumni.job.post'].sudo()
        domain = [('active', '=', True)]
        if search:
            domain.append('|')
            domain.append(('title', 'ilike', search))
            domain.append(('company_name', 'ilike', search))
        total = JobPost.search_count(domain)
        page = int(page)
        step = 20
        pager = portal_pager(url='/my/jobs', url_args={'search': search}, total=total, page=page, step=step)
        job_posts = JobPost.search(domain, limit=step, offset=pager['offset'], order='create_date desc')
        alumni = None
        if self._get_portal_role() == 'alumni':
            alumni = self._get_current_alumni()
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_jobs',
            'job_posts': job_posts,
            'pager': pager,
            'search': search,
            'current_alumni': alumni,
        })
        return request.render('nspp.portal_my_jobs', values)

    @http.route('/my/jobs/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_jobs_add(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        if post.get('title') and post.get('company_name'):
            request.env['nspp.alumni.job.post'].create({
                'alumni_id': alumni.id,
                'title': post['title'],
                'company_name': post['company_name'],
                'description': post.get('description'),
                'apply_link': post.get('apply_link'),
            })
        return request.redirect('/my/jobs')

    @http.route('/my/jobs/<int:job_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_jobs_delete(self, job_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        line = request.env['nspp.alumni.job.post'].browse(job_id)
        if line.alumni_id == alumni:
            line.unlink()
        return request.redirect('/my/jobs')

    # ------------------------------------------------------------------
    # Alumni events & reunions (RSVP)
    # ------------------------------------------------------------------
    @http.route('/my/alumni/events', type='http', auth='user', website=True)
    def nspp_alumni_events(self, **kw):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        events = request.env['nspp.session'].sudo().search([('is_alumni_event', '=', True)], order='date asc')
        my_rsvp_session_ids = request.env['nspp.alumni.event.rsvp'].search(
            [('alumni_id', '=', alumni.id)]).mapped('session_id').ids
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_alumni_events',
            'events': events,
            'my_rsvp_session_ids': my_rsvp_session_ids,
        })
        return request.render('nspp.portal_alumni_events', values)

    @http.route('/my/alumni/events/<int:session_id>/rsvp', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_event_rsvp(self, session_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        session = request.env['nspp.session'].sudo().browse(session_id)
        if session.exists() and session.is_alumni_event:
            existing = request.env['nspp.alumni.event.rsvp'].search(
                [('alumni_id', '=', alumni.id), ('session_id', '=', session_id)], limit=1)
            if not existing:
                request.env['nspp.alumni.event.rsvp'].create({'alumni_id': alumni.id, 'session_id': session_id})
        return request.redirect('/my/alumni/events')

    @http.route('/my/alumni/events/<int:session_id>/cancel', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_event_rsvp_cancel(self, session_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        request.env['nspp.alumni.event.rsvp'].search(
            [('alumni_id', '=', alumni.id), ('session_id', '=', session_id)]).unlink()
        return request.redirect('/my/alumni/events')

    # ------------------------------------------------------------------
    # Alumni directory: "Connect" (contact request) + student referral
    # ------------------------------------------------------------------
    @http.route('/my/alumni/<int:alumni_id>/connect', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_connect(self, alumni_id, **post):
        current_role = self._get_portal_role()
        if current_role not in ('student', 'alumni'):
            return request.redirect('/my/alumni')
        target = request.env['nspp.alumni'].sudo().browse(alumni_id)
        if target.exists() and target.allow_contact and target.user_id and target.user_id.id != request.env.uid:
            requester_name = request.env.user.name
            request.env['nspp.notification'].notify(
                sender_user=request.env.user,
                message='%s would like to connect with you on NSPP.' % requester_name,
                receiver_user=target.user_id,
            )
        return request.redirect('/my/alumni')

    @http.route('/my/students/<int:student_id>/refer', type='http', auth='user', website=True, methods=['POST'])
    def nspp_student_refer(self, student_id, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        company = alumni.employer_id.company_name if alumni.employer_id else alumni.current_company
        if not company:
            return request.redirect('/my/students')
        student = request.env['nspp.student'].sudo().browse(student_id)
        if student.exists():
            message = 'Alumnus %s referred student %s for a role at %s.' % (alumni.name, student.name, company)
            request.env['nspp.notification'].notify(
                sender_user=request.env.user, message=message,
                receiver_group_xmlid='nspp.group_nspp_noric', record=student,
            )
            if alumni.employer_id and alumni.employer_id.user_id:
                request.env['nspp.notification'].notify(
                    sender_user=request.env.user, message=message,
                    receiver_user=alumni.employer_id.user_id, record=student,
                )
        return request.redirect('/my/students')

    @http.route('/my/alumni/profile/employment-status', type='http', auth='user', website=True, methods=['POST'])
    def nspp_alumni_employment_status_update(self, **post):
        guard = self._alumni_guard()
        if guard:
            return guard
        alumni = self._get_current_alumni()
        status = post.get('employment_status')
        valid_statuses = dict(alumni._fields['employment_status'].selection)
        if status not in valid_statuses:
            return request.redirect('/my/alumni/profile')
        # Same "only write what was actually submitted" pattern as nspp_profile_update —
        # this form only carries employment fields, so keep it that way.
        simple_fields = [
            'employment_status',
            'internship_type', 'internship_company', 'internship_designation', 'internship_tasks',
            'internship_progress', 'hr_name', 'hr_email', 'hr_phone',
            'job_type', 'job_company', 'job_designation',
            'business_name', 'business_email', 'business_type', 'business_address', 'business_description',
            'higher_education_is_local', 'higher_education_institute', 'higher_education_email',
            'higher_education_program', 'higher_education_degree', 'higher_education_country',
            'higher_education_start_year', 'higher_education_completion_year',
            'higher_education_status', 'higher_education_funding', 'higher_education_funding_org',
        ]
        vals = {f: post.get(f) for f in simple_fields if f in post}
        if 'internship_hours' in post:
            vals['internship_hours'] = float(post['internship_hours']) if post.get('internship_hours') else 0.0
        if 'internship_start_date' in post:
            vals['internship_start_date'] = post.get('internship_start_date') or False
        if 'internship_end_date' in post:
            vals['internship_end_date'] = post.get('internship_end_date') or False
        if 'job_start_date' in post:
            vals['job_start_date'] = post.get('job_start_date') or False
        if 'job_is_current_submitted' in post:
            is_current = bool(post.get('job_is_current'))
            vals['job_is_current'] = is_current
            vals['job_end_date'] = False if is_current else (post.get('job_end_date') or False)
        elif 'job_end_date' in post:
            vals['job_end_date'] = post.get('job_end_date') or False
        if 'higher_education_institute_id' in post:
            vals['higher_education_institute_id'] = int(post['higher_education_institute_id']) if post.get('higher_education_institute_id') else False
        alumni.write(vals)
        return request.redirect('/my/alumni/profile')

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    @http.route('/my/notifications', type='http', auth='user', website=True)
    def nspp_notifications(self, **kw):
        notifications = request.env['nspp.notification'].search([], order='create_date desc', limit=80)
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_notifications',
            'notifications': notifications,
        })
        return request.render('nspp.portal_my_notifications', values)

    @http.route('/my/notifications/<int:notification_id>/read', type='http', auth='user', website=True, methods=['POST'])
    def nspp_notification_read(self, notification_id, **post):
        # ir.rule (rule_nspp_notification_own) enforces this can only touch a notification
        # addressed to the current user; write() raises AccessError otherwise.
        request.env['nspp.notification'].browse(notification_id).action_mark_read()
        return request.redirect('/my/notifications')

    @http.route('/my/notifications/read-all', type='http', auth='user', website=True, methods=['POST'])
    def nspp_notifications_read_all(self, **post):
        request.env['nspp.notification'].search([('is_read', '=', False)]).action_mark_read()
        return request.redirect('/my/notifications')

    # ------------------------------------------------------------------
    # My Sessions (student/alumni view of what faculty registered them for)
    # ------------------------------------------------------------------
    @http.route('/my/sessions', type='http', auth='user', website=True)
    def nspp_sessions(self, **kw):
        if self._get_portal_role() == 'faculty':
            return request.redirect('/my/faculty/sessions')
        student = self._get_current_student()
        registrations = request.env['nspp.session.registration'].search(
            [('student_id', '=', student.id)], order='create_date desc')
        registered_session_ids = registrations.mapped('session_id').ids
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_sessions',
            'registrations': registrations,
            # All scheduled sessions, so a student can see what's coming even before a
            # faculty advisor has registered them for it.
            'upcoming_sessions': request.env['nspp.session'].search(
                [('id', 'not in', registered_session_ids)], order='date asc', limit=20),
        })
        return request.render('nspp.portal_my_sessions', values)

    # ------------------------------------------------------------------
    # Employer directory (read-only, mirrors the alumni directory)
    # ------------------------------------------------------------------
    @http.route('/my/employers', type='http', auth='user', website=True)
    def nspp_employers(self, search='', page=1, **kw):
        # sudo(): same reasoning as the alumni directory — students/alumni/faculty have no
        # direct ACL on nspp.employer, this is a curated read-only listing of validated employers.
        Employer = request.env['nspp.employer'].sudo()
        domain = [('is_validated', '=', True)]
        if search:
            domain.append(('company_name', 'ilike', search))
        total = Employer.search_count(domain)
        page = int(page)
        step = 20
        pager = portal_pager(url='/my/employers', url_args={'search': search}, total=total, page=page, step=step)
        employers = Employer.search(domain, limit=step, offset=pager['offset'], order='company_name')
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_employers',
            'employers': employers,
            'pager': pager,
            'search': search,
        })
        return request.render('nspp.portal_my_employers', values)

    # ------------------------------------------------------------------
    # Extra CV file versions (nspp.student.cv), separate from the generated PDF
    # ------------------------------------------------------------------
    @http.route('/my/profile/cvfile/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_cvfile_add(self, **post):
        student = self._get_current_student()
        cv_file = request.httprequest.files.get('cv_file')
        if cv_file and cv_file.filename:
            request.env['nspp.student.cv'].create({
                'student_id': student.id,
                'cv_file': base64.b64encode(cv_file.read()),
                'cv_filename': cv_file.filename,
                'discipline_id': int(post['discipline_id']) if post.get('discipline_id') else False,
            })
        return request.redirect('/my/cv')

    @http.route('/my/profile/cvfile/<int:cv_id>/delete', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_cvfile_delete(self, cv_id, **post):
        student = self._get_current_student()
        line = request.env['nspp.student.cv'].browse(cv_id)
        if line.student_id == student:
            line.unlink()
        return request.redirect('/my/cv')

    # ------------------------------------------------------------------
    # Advisor messaging (student/alumni <-> their faculty advisor)
    # ------------------------------------------------------------------
    @http.route('/my/profile/message/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_profile_message_add(self, **post):
        student = self._get_current_student()
        if post.get('body') and student.advisor_id:
            request.env['nspp.student.message'].create({
                'student_id': student.id,
                'body': post['body'],
                'is_from_faculty': False,
            })
        return request.redirect('/my/profile#tab-personal')

    @http.route('/my/faculty/student/<int:student_id>/message/new', type='http', auth='user', website=True, methods=['POST'])
    def nspp_faculty_student_message_add(self, student_id, **post):
        guard = self._faculty_guard()
        if guard:
            return guard
        faculty = self._get_current_faculty()
        student = request.env['nspp.student'].browse(student_id)
        if student in faculty.student_ids and post.get('body'):
            request.env['nspp.student.message'].create({
                'student_id': student.id,
                'body': post['body'],
                'is_from_faculty': True,
            })
        return request.redirect('/my/faculty/profile#tab-fstudents')

    # ------------------------------------------------------------------
    # Employer directory: "express interest" instead of waiting to be found
    # ------------------------------------------------------------------
    @http.route('/my/employers/<int:employer_id>/interest', type='http', auth='user', website=True, methods=['POST'])
    def nspp_employer_interest(self, employer_id, **post):
        if self._get_portal_role() not in ('student', 'alumni'):
            return request.redirect('/my/employers')
        student = self._get_current_student()
        # sudo(): employer directory is already sudo()-listed; re-browse the same way to notify.
        employer = request.env['nspp.employer'].sudo().browse(employer_id)
        if employer.exists():
            message = 'Student %s expressed interest in %s.' % (student.name, employer.company_name)
            request.env['nspp.notification'].notify(
                sender_user=request.env.user, message=message,
                receiver_group_xmlid='nspp.group_nspp_noric', record=student,
            )
            if employer.user_id:
                request.env['nspp.notification'].notify(
                    sender_user=request.env.user, message=message,
                    receiver_user=employer.user_id, record=student,
                )
        return request.redirect('/my/employers')

    # ------------------------------------------------------------------
    # Public, shareable CV link
    # ------------------------------------------------------------------
    @http.route('/my/cv/share/generate', type='http', auth='user', website=True, methods=['POST'])
    def nspp_cv_share_generate(self, **post):
        student = self._get_current_student()
        student.action_get_or_create_cv_token()
        return request.redirect('/my/cv')

    @http.route('/my/cv/share/reset', type='http', auth='user', website=True, methods=['POST'])
    def nspp_cv_share_reset(self, **post):
        student = self._get_current_student()
        student.action_reset_cv_token()
        return request.redirect('/my/cv')

    @http.route('/cv/public/<string:token>', type='http', auth='public', website=True)
    def nspp_cv_public(self, token, **kw):
        # sudo(): anonymous/public visitor has no ACL on nspp.student; the random token is the
        # access control here (opt-in share link, reset any time from /my/cv).
        student = request.env['nspp.student'].sudo().search([('cv_public_token', '=', token)], limit=1)
        if not student:
            return request.not_found()
        student.write({
            'cv_share_view_count': student.cv_share_view_count + 1,
            'cv_share_last_viewed': fields.Datetime.now(),
        })
        report = request.env.ref('nspp.action_report_nspp_student_cv').sudo()
        pdf_content, _report_type = report._render_qweb_pdf('nspp.report_nspp_student_cv', [student.id])
        return request.make_response(pdf_content, headers=[
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', 'inline; filename="%s-CV.pdf"' % (student.name or 'CV')),
        ])

    # ------------------------------------------------------------------
    # Peer directory (validated students only, read-only)
    # ------------------------------------------------------------------
    @http.route('/my/students', type='http', auth='user', website=True)
    def nspp_students_directory(self, search='', page=1, **kw):
        # sudo(): same pattern as the alumni/employer directories — this is a curated,
        # read-only listing of validated classmates for team-project networking.
        Student = request.env['nspp.student'].sudo()
        domain = [('is_validated', '=', True), ('state', '=', 'student')]
        if search:
            domain.append(('name', 'ilike', search))
        total = Student.search_count(domain)
        page = int(page)
        step = 20
        pager = portal_pager(url='/my/students', url_args={'search': search}, total=total, page=page, step=step)
        peer_students = Student.search(domain, limit=step, offset=pager['offset'], order='name')
        current_alumni = self._get_current_alumni() if self._get_portal_role() == 'alumni' else None
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_students',
            'peer_students': peer_students,
            'pager': pager,
            'search': search,
            'current_alumni': current_alumni,
        })
        return request.render('nspp.portal_my_students', values)

    # ------------------------------------------------------------------
    # Login activity (lightweight companion to the built-in password-change page)
    # ------------------------------------------------------------------
    @http.route('/my/security/activity', type='http', auth='user', website=True)
    def nspp_security_activity(self, **kw):
        # res.users.log has no ACL for portal users; sudo() + filter strictly to the
        # current user's own rows (their login timestamps only).
        last_login = request.env['res.users.log'].sudo().search(
            [('create_uid', '=', request.env.uid)], order='create_date desc', limit=1)
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'nspp_security_activity',
            'last_login': last_login,
        })
        return request.render('nspp.portal_security_activity', values)


class NsppPublicProjects(http.Controller):
    """Public, unauthenticated employer-facing project showcase — separate from the /my/*
    portal above, which requires a login. Uses website.layout, not portal.portal_layout."""

    # ------------------------------------------------------------------
    # Listing: search + filters (type, discipline, tool tag)
    # ------------------------------------------------------------------
    @http.route('/projects', type='http', auth='public', website=True)
    def nspp_public_projects(self, search='', project_type='', discipline_id='', tool='', page=1, **kw):
        Project = request.env['nspp.project'].sudo()
        domain = [('published', '=', True)]
        if search:
            domain += ['|', '|', ('title', 'ilike', search), ('description', 'ilike', search), ('tools_used', 'ilike', search)]
        if project_type:
            domain.append(('project_type', '=', project_type))
        if discipline_id:
            domain.append(('student_ids.discipline_id', '=', int(discipline_id)))
        if tool:
            domain.append(('tools_used', 'ilike', tool))
        total = Project.search_count(domain)
        page = int(page)
        step = 12
        pager = portal_pager(
            url='/projects',
            url_args={'search': search, 'project_type': project_type, 'discipline_id': discipline_id, 'tool': tool},
            total=total, page=page, step=step)
        projects = Project.search(domain, limit=step, offset=pager['offset'], order='create_date desc')

        # Tag cloud built from tools_used across all published projects. Fine at this scale;
        # would need a proper tags model instead of ad-hoc string splitting if this grows large.
        tag_counts = {}
        for p in Project.search([('published', '=', True)]):
            for t in (p.tools_used or '').split(','):
                t = t.strip()
                if t:
                    tag_counts[t] = tag_counts.get(t, 0) + 1
        # QWeb only HTML-escapes attribute values, it does not URL-encode them — a raw tool
        # name containing '+', '#', '&' or a space would corrupt the query string (e.g. "C++"
        # becomes "C  " once the server decodes '+' as a space). Pre-encode here instead of
        # trusting the template to do it.
        top_tags = [
            (name, urllib.parse.quote_plus(name), count)
            for name, count in sorted(tag_counts.items(), key=lambda item: -item[1])[:15]
        ]

        values = {
            'projects': projects,
            'pager': pager,
            'search': search,
            'project_type': project_type,
            'discipline_id': discipline_id,
            'tool': tool,
            'top_tags': top_tags,
            'directory_disciplines': request.env['nspp.discipline'].sudo().search([]),
        }
        return request.render('nspp.public_projects_list', values)

    # ------------------------------------------------------------------
    # Detail: team, media, "more from this team", employer select
    # ------------------------------------------------------------------
    @http.route('/projects/<int:project_id>', type='http', auth='public', website=True)
    def nspp_public_project_detail(self, project_id, selected=False, **kw):
        project = request.env['nspp.project'].sudo().browse(project_id)
        if not project.exists() or not project.published:
            return request.not_found()
        project.write({'view_count': project.view_count + 1})

        other_projects = request.env['nspp.project'].sudo().search([
            ('id', '!=', project.id), ('published', '=', True),
            ('student_ids', 'in', project.student_ids.ids),
        ], limit=6)

        is_employer = bool(request.env.user) and not request.env.user._is_public() \
            and request.env.user.has_group('nspp.group_nspp_employer')

        values = {
            'project': project,
            'other_projects': other_projects,
            'is_employer': is_employer,
            'main_object': project,
            'selected': bool(selected),
        }
        return request.render('nspp.public_project_detail', values)

    @http.route('/projects/<int:project_id>/report.pdf', type='http', auth='public', website=True)
    def nspp_public_project_report(self, project_id, **kw):
        project = request.env['nspp.project'].sudo().browse(project_id)
        if not project.exists() or not project.published:
            return request.not_found()
        report = request.env.ref('nspp.action_report_nspp_project').sudo()
        pdf_content, _report_type = report._render_qweb_pdf('nspp.report_nspp_project', [project.id])
        return request.make_response(pdf_content, headers=[
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', 'inline; filename="%s.pdf"' % (project.title or 'project')),
        ])

    @http.route('/projects/<int:project_id>/select/<int:student_id>', type='http', auth='user', website=True, methods=['POST'])
    def nspp_public_project_select(self, project_id, student_id, **post):
        # Formal interview-selection path: only real employer accounts, and only for a team
        # member of this specific published project (bounded by data already public on this
        # very page) — action_select_student() itself sudo()-writes the student, so this
        # ownership-style check is what keeps it from being an open IDOR.
        if not request.env.user.has_group('nspp.group_nspp_employer'):
            return request.redirect('/projects/%d' % project_id)
        employer = request.env['nspp.employer'].search([('user_id', '=', request.env.uid)], limit=1)
        project = request.env['nspp.project'].sudo().browse(project_id)
        student = request.env['nspp.student'].sudo().browse(student_id)
        if employer and project.exists() and student in project.student_ids:
            employer.action_select_student(student, feedback=post.get('feedback', ''))
        return request.redirect('/projects/%d?selected=1' % project_id)


class NsppBackendExports(http.Controller):
    """CSV exports for internal (backend) users — DOU/Higher Authority/NORIC, not portal roles."""

    @http.route('/nspp/students/export.csv', type='http', auth='user')
    def nspp_students_export(self, **kw):
        user = request.env.user
        if not (user.has_group('nspp.group_nspp_dou')
                or user.has_group('nspp.group_nspp_higher_authority')
                or user.has_group('nspp.group_nspp_noric')):
            raise werkzeug.exceptions.Forbidden()

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['Name', 'NIMS Code', 'Discipline', 'Interview Status', 'Employer', 'Feedback', 'DoU Comment'])
        for student in request.env['nspp.student'].sudo().search([], order='name'):
            writer.writerow([
                student.name, student.nims_code, student.discipline_id.name or '',
                student.interview_status, student.employer_id.company_name or '',
                student.feedback or '', student.dou_comment or '',
            ])
        return request.make_response(buffer.getvalue(), headers=[
            ('Content-Type', 'text/csv'),
            ('Content-Disposition', 'attachment; filename="nspp-students-status.csv"'),
        ])
