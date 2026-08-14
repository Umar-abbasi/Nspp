import base64
import csv
import io

from odoo import fields, models
from odoo.exceptions import UserError


class NsppBulkStudentUploadWizard(models.TransientModel):
    _name = 'nspp.bulk.student.upload.wizard'
    _description = 'NORIC: Bulk Student Upload'

    csv_file = fields.Binary(string='CSV File', required=True,
                              help='Columns: name, cnic, email, phone, discipline, semester')
    csv_filename = fields.Char()
    create_login = fields.Boolean(
        string='Also Create Logins', default=True,
        help='Uses CNIC as the initial password, same as Configuration > Create Login.')

    def action_confirm(self):
        self.ensure_one()
        try:
            content = base64.b64decode(self.csv_file).decode('utf-8-sig')
        except Exception:
            raise UserError('Could not read the file — please upload a UTF-8 CSV.')

        reader = csv.DictReader(io.StringIO(content))
        required = {'name', 'cnic'}
        if not reader.fieldnames or not required.issubset({(f or '').strip().lower() for f in reader.fieldnames}):
            raise UserError('CSV must have at least "name" and "cnic" columns.')

        Discipline = self.env['nspp.discipline']
        Student = self.env['nspp.student']
        created, skipped, logins_created = 0, 0, 0

        for row in reader:
            row = {(k or '').strip().lower(): (v or '').strip() for k, v in row.items()}
            if not row.get('name') or not row.get('cnic'):
                skipped += 1
                continue
            if Student.search_count([('cnic', '=', row['cnic'])]):
                skipped += 1
                continue

            discipline_id = False
            if row.get('discipline'):
                discipline = Discipline.search([('name', '=ilike', row['discipline'])], limit=1)
                discipline_id = discipline.id if discipline else False

            student = Student.create({
                'name': row['name'],
                'cnic': row['cnic'],
                'email': row.get('email') or False,
                'phone': row.get('phone') or False,
                'semester': row.get('semester') or False,
                'discipline_id': discipline_id,
            })
            created += 1

            if self.create_login and row.get('email'):
                if not self.env['res.users'].search_count([('login', '=', row['email'])]):
                    user = self.env['res.users'].create({
                        'name': row['name'],
                        'login': row['email'],
                        'email': row['email'],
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
