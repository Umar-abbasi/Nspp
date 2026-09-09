import base64
import csv
import io

from odoo import fields, models
from odoo.exceptions import UserError


class NsppBulkStudentUploadWizard(models.TransientModel):
    _name = 'nspp.bulk.student.upload.wizard'
    _description = 'NORIC: Bulk Student Upload'

    csv_file = fields.Binary(
        string='CSV File', required=True,
        help='Columns: name, cnic, nims_code, email, phone, discipline, semester, department, program, batch')
    csv_filename = fields.Char()
    create_login = fields.Boolean(
        string='Also Create Logins', default=True,
        help='Login is the Nutech ID; uses CNIC as the initial password, same as Configuration > Create Login.')

    def action_confirm(self):
        self.ensure_one()
        try:
            content = base64.b64decode(self.csv_file).decode('utf-8-sig')
        except Exception:
            raise UserError('Could not read the file — please upload a UTF-8 CSV.')

        reader = csv.DictReader(io.StringIO(content))
        required = {'name', 'cnic', 'nims_code'}
        if not reader.fieldnames or not required.issubset({(f or '').strip().lower() for f in reader.fieldnames}):
            raise UserError('CSV must have at least "name", "cnic" and "nims_code" (Nutech ID) columns.')

        Discipline = self.env['nspp.discipline']
        Program = self.env['nspp.academic.program']
        Batch = self.env['nspp.program.batch']
        Student = self.env['nspp.student']
        created, skipped, logins_created = 0, 0, 0

        for row in reader:
            row = {(k or '').strip().lower(): (v or '').strip() for k, v in row.items()}
            if not row.get('name') or not row.get('cnic') or not row.get('nims_code'):
                skipped += 1
                continue
            if Student.search_count([('cnic', '=', row['cnic'])]):
                skipped += 1
                continue

            discipline_id = False
            if row.get('discipline'):
                discipline = Discipline.search([('name', '=ilike', row['discipline'])], limit=1)
                discipline_id = discipline.id if discipline else False

            batch_id = False
            if row.get('batch'):
                batch_domain = [('name', '=ilike', row['batch'])]
                if row.get('program'):
                    program = Program.search([('name', '=ilike', row['program'])], limit=1)
                    if program:
                        batch_domain.append(('program_id', '=', program.id))
                if row.get('department'):
                    batch_domain.append(('department_id.name', '=ilike', row['department']))
                batch = Batch.search(batch_domain, limit=1)
                batch_id = batch.id if batch else False

            student = Student.create({
                'name': row['name'],
                'cnic': row['cnic'],
                'nims_code': row['nims_code'],
                'email': row.get('email') or False,
                'phone': row.get('phone') or False,
                'semester': int(row['semester']) if row.get('semester', '').isdigit() else False,
                'discipline_id': discipline_id,
                'batch_id': batch_id,
            })
            created += 1

            if self.create_login:
                if not self.env['res.users'].search_count([('login', '=', row['nims_code'])]):
                    user = self.env['res.users'].create({
                        'name': row['name'],
                        'login': row['nims_code'],
                        'email': row.get('email') or False,
                        'password': row['cnic'],
                        'group_ids': [(6, 0, [self.env.ref('nspp.group_nspp_student').id])],
                        'must_change_password': True,
                    })
                    student.write({'user_id': user.id})
                    logins_created += 1

        self.env['nspp.audit.log'].log(
            'bulk_upload', 'nspp.student', 'CSV upload: %s created, %s skipped, %s logins' % (created, skipped, logins_created))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Bulk Upload Complete',
                'message': '%s students created, %s skipped (duplicate CNIC or missing data), %s logins created.' % (
                    created, skipped, logins_created),
                'sticky': True,
            },
        }
