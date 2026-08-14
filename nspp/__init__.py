from . import models
from . import wizard
from . import controllers


def post_init_hook(env):
    """Grant the standard Odoo Administrator full NSPP (NORIC) access on install,
    otherwise a freshly installed instance shows nobody in any NSPP group and
    every role-scoped menu disappears except the ungated Notifications one."""
    admin = env.ref('base.user_admin', raise_if_not_found=False)
    noric = env.ref('nspp.group_nspp_noric', raise_if_not_found=False)
    if admin and noric:
        admin.write({'group_ids': [(4, noric.id)]})
