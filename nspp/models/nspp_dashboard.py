from odoo import api, fields, models


class NsppDashboard(models.TransientModel):
    _name = 'nspp.dashboard'
    _description = 'NSPP Dashboard'

    @api.model
    def _get_role(self):
        # Server-authoritative: group_nspp_noric implies group_nspp_dsl/_dou/_higher_authority
        # (see nspp_groups.xml), so a NORIC user is technically a member of all four groups.
        # Never trust a client-supplied role — pick the highest-privilege one they actually hold.
        user = self.env.user
        if user.has_group('nspp.group_nspp_noric'):
            return 'noric'
        if user.has_group('nspp.group_nspp_higher_authority'):
            return 'higher_authority'
        if user.has_group('nspp.group_nspp_dou'):
            return 'dou'
        if user.has_group('nspp.group_nspp_dsl'):
            return 'dsl'
        return 'noric'  # unreachable for anyone without dashboard ACL access in the first place

    @api.model
    def get_dashboard_data(self, discipline_id=None, date_from=None, date_to=None):
        role = self._get_role()
        Student = self.env['nspp.student']

        student_domain = []
        if discipline_id:
            student_domain.append(('discipline_id', '=', int(discipline_id)))
        active_student_domain = student_domain + [('state', '=', 'student')]

        result = {
            'role': role,
            'filters': {'discipline_id': discipline_id, 'date_from': date_from, 'date_to': date_to},
            'disciplines': [{'id': d.id, 'name': d.name} for d in self.env['nspp.discipline'].search([])],
        }

        total_students = Student.search_count(active_student_domain)
        successful_interviews = Student.search_count(active_student_domain + [('interview_status', '=', 'successful')])
        placement_rate = round(100 * successful_interviews / total_students) if total_students else 0

        if role in ('noric', 'higher_authority'):
            employment_data = Student.read_group(active_student_domain, ['employment_status'], ['employment_status'])
            employment_map = {row['employment_status']: row['employment_status_count'] for row in employment_data}
            result['employment_status'] = {
                'unemployed': employment_map.get('unemployed', 0),
                'internship': employment_map.get('internship', 0),
                'job': employment_map.get('job', 0),
                'self_business': employment_map.get('self_business', 0),
                'higher_education': employment_map.get('higher_education', 0),
            }
            result['max_status'] = max(result['employment_status'].values()) or 1

            interview_data = Student.read_group(active_student_domain, ['interview_status'], ['interview_status'])
            interview_map = {row['interview_status']: row['interview_status_count'] for row in interview_data}
            result['interview_status'] = {
                'pending': interview_map.get('pending', 0),
                'successful': interview_map.get('successful', 0),
            }

            discipline_data = Student.read_group(
                active_student_domain + [('discipline_id', '!=', False)],
                ['discipline_id'], ['discipline_id'], orderby='discipline_id_count desc', limit=8)
            result['by_discipline'] = [
                {'name': row['discipline_id'][1], 'count': row['discipline_id_count']}
                for row in discipline_data
            ]

        if role == 'noric':
            Faculty = self.env['nspp.faculty']
            Employer = self.env['nspp.employer']
            Alumni = self.env['nspp.alumni']
            Session = self.env['nspp.session']
            Registration = self.env['nspp.session.registration']
            Project = self.env['nspp.project']

            session_domain = []
            if date_from:
                session_domain.append(('date', '>=', date_from))
            if date_to:
                session_domain.append(('date', '<=', date_to))

            result['kpis'] = {
                'total_students': total_students,
                'total_alumni': Student.search_count(student_domain + [('state', '=', 'alumni')]) + Alumni.search_count([]),
                'total_faculty': Faculty.search_count([]),
                'total_employers': Employer.search_count([]),
                'total_sessions': Session.search_count(session_domain),
                'total_projects': Project.search_count([]),
                'published_projects': Project.search_count([('published', '=', True)]),
                'pending_validations': (
                    Student.search_count(student_domain + [('is_validated', '=', False)])
                    + Faculty.search_count([('is_validated', '=', False)])
                    + Employer.search_count([('is_validated', '=', False)])
                    + Alumni.search_count([('is_validated', '=', False)])
                ),
                'total_registrations': Registration.search_count([]),
                'feedback_given': Registration.search_count([('has_feedback', '=', True)]),
                'placement_rate': placement_rate,
            }

            # §12 NORIC/ICT dashboard additions — internship placement + higher-education split
            Internship = self.env['nspp.internship']
            total_internships = Internship.search_count([])
            result['kpis'].update({
                'internships_seeking': Internship.search_count([('placement_status', '=', 'seeking')]),
                'internships_placed': Internship.search_count([('placement_status', '=', 'placed')]),
                'internship_completion_rate': (
                    round(100 * Internship.search_count([('completed', '=', True)]) / total_internships)
                    if total_internships else 0
                ),
                'internship_to_employment': Internship.search_count([('employment_offered', '=', True), ('offer_accepted', '=', True)]),
            })

            higher_ed_domain = [('employment_status', '=', 'higher_education')]
            result['higher_education_breakdown'] = {
                'masters': Alumni.search_count(higher_ed_domain + [('higher_education_degree', 'in', ('masters', 'ms', 'mphil'))]),
                'phd': Alumni.search_count(higher_ed_domain + [('higher_education_degree', '=', 'phd')]),
                'pakistan': Alumni.search_count(higher_ed_domain + [('higher_education_is_local', '=', 'local')]),
                'overseas': Alumni.search_count(higher_ed_domain + [('higher_education_is_local', '=', 'international')]),
                'scholarship': Alumni.search_count(higher_ed_domain + [('higher_education_funding', 'in', ('scholarship', 'sponsored'))]),
                'self_funded': Alumni.search_count(higher_ed_domain + [('higher_education_funding', '=', 'self')]),
            }

            sessions = Session.search(session_domain, order='date desc', limit=5)
            result['recent_sessions'] = [{
                'name': s.name,
                'date': s.date and s.date.strftime('%d %b %Y') or '',
                'registrations': len(s.registration_ids),
            } for s in sessions]

            recent_students = Student.search(active_student_domain, order='id desc', limit=6)
            result['recent_students'] = [{
                'name': s.name,
                'discipline': s.discipline_id.name or '-',
                'employment_status': s.employment_status,
                'is_validated': s.is_validated,
            } for s in recent_students]

            # Registration trend: last 6 months of student sign-ups.
            # The count key's exact name (__count vs <field>_count vs <field:granularity>_count)
            # has varied across Odoo versions/builds, so don't assume one — take the first key
            # that looks like a count instead of hardcoding a name that broke twice already.
            monthly = Student.read_group([], ['create_date'], ['create_date:month'], orderby='create_date asc')
            result['monthly_registrations'] = []
            for row in monthly[-6:]:
                label = row.get('create_date:month') or row.get('create_date') or ''
                count = row.get('__count')
                if count is None:
                    count = next((v for k, v in row.items() if k.endswith('_count')), 0)
                result['monthly_registrations'].append({'label': label, 'count': count})
            result['max_monthly'] = max([row['count'] for row in result['monthly_registrations']], default=0) or 1

        elif role == 'dou':
            students_needing_comment = Student.search(
                student_domain + [('feedback', '!=', False), ('dou_comment', '=', False)], limit=10)
            result['kpis'] = {
                'total_students': total_students,
                'interview_successful': successful_interviews,
                'interview_pending': Student.search_count(active_student_domain + [('interview_status', '=', 'pending')]),
                'awaiting_comment': Student.search_count(student_domain + [('feedback', '!=', False), ('dou_comment', '=', False)]),
            }
            result['interview_status'] = {
                'pending': result['kpis']['interview_pending'],
                'successful': successful_interviews,
            }
            result['students_needing_comment'] = [{
                'id': s.id, 'name': s.name, 'employer': s.employer_id.company_name or '',
            } for s in students_needing_comment]

        elif role == 'dsl':
            Session = self.env['nspp.session']
            Registration = self.env['nspp.session.registration']
            session_domain = []
            if date_from:
                session_domain.append(('date', '>=', date_from))
            if date_to:
                session_domain.append(('date', '<=', date_to))
            total_registrations = Registration.search_count([])
            feedback_given = Registration.search_count([('has_feedback', '=', True)])
            result['kpis'] = {
                'total_sessions': Session.search_count(session_domain),
                'total_registrations': total_registrations,
                'feedback_given': feedback_given,
                'feedback_missing': total_registrations - feedback_given,
            }
            result['feedback_completion_pct'] = round(100 * feedback_given / total_registrations) if total_registrations else 0
            sessions = Session.search(session_domain, order='date desc', limit=8)
            result['recent_sessions'] = [{
                'name': s.name,
                'date': s.date and s.date.strftime('%d %b %Y') or '',
                'registrations': len(s.registration_ids),
            } for s in sessions]
            awaiting = Registration.search([('has_feedback', '=', False)], limit=10)
            result['sessions_awaiting_feedback'] = [{
                'session': r.session_id.name, 'student': r.student_id.name, 'faculty': r.faculty_id.name or '-',
            } for r in awaiting]

        elif role == 'higher_authority':
            Employer = self.env['nspp.employer']
            Alumni = self.env['nspp.alumni']
            result['kpis'] = {
                'total_students': total_students,
                'total_alumni': Alumni.search_count([]),
                'total_employers': Employer.search_count([]),
                'placement_rate': placement_rate,
            }

        return result
