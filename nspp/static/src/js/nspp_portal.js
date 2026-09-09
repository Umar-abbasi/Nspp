function nsppInitSidebarToggle() {
    var toggle = document.getElementById('nsppSidebarToggle');
    var sidebar = document.getElementById('nsppSidebar');
    if (toggle && sidebar) {
        toggle.addEventListener('click', function () {
            sidebar.classList.toggle('nspp-sidebar--open');
        });
    }
}

// Replaces every `<textarea class="nspp-rte">` with a small contenteditable
// rich-text box (bold/italic/underline/lists) that keeps the original
// textarea in sync (hidden) so normal form POSTs are unaffected.
function nsppInitRichText() {
    var TOOLBAR_BUTTONS = [
        { cmd: 'bold', icon: 'fa-bold', title: 'Bold' },
        { cmd: 'italic', icon: 'fa-italic', title: 'Italic' },
        { cmd: 'underline', icon: 'fa-underline', title: 'Underline' },
        { cmd: 'insertUnorderedList', icon: 'fa-list-ul', title: 'Bullet List' },
        { cmd: 'insertOrderedList', icon: 'fa-list-ol', title: 'Numbered List' },
    ];
    document.querySelectorAll('textarea.nspp-rte').forEach(function (textarea) {
        if (textarea.dataset.nsppRteInit) {
            return;
        }
        textarea.dataset.nsppRteInit = '1';

        var wrap = document.createElement('div');
        wrap.className = 'nspp-rte-wrap';

        var toolbar = document.createElement('div');
        toolbar.className = 'nspp-rte-toolbar';
        TOOLBAR_BUTTONS.forEach(function (btn) {
            var b = document.createElement('button');
            b.type = 'button';
            b.className = 'nspp-rte-btn';
            b.title = btn.title;
            b.innerHTML = '<i class="fa ' + btn.icon + '"></i>';
            b.addEventListener('click', function () {
                editor.focus();
                document.execCommand(btn.cmd, false, null);
                sync();
            });
            toolbar.appendChild(b);
        });

        var editor = document.createElement('div');
        editor.className = 'nspp-rte-editor';
        editor.contentEditable = 'true';
        editor.innerHTML = textarea.value;

        function sync() {
            textarea.value = editor.innerHTML;
        }
        editor.addEventListener('input', sync);
        editor.addEventListener('blur', sync);

        var form = textarea.closest('form');
        if (form) {
            form.addEventListener('submit', sync);
        }

        textarea.classList.add('d-none');
        wrap.appendChild(toolbar);
        wrap.appendChild(editor);
        textarea.parentNode.insertBefore(wrap, textarea);
    });
}

// For any "Currently studying/working here" checkbox (class nspp-current-toggle,
// data-target pointing at the paired End Date input): disable + clear the End
// Date field while checked so it can't be edited/submitted alongside "current".
function nsppInitCurrentToggles() {
    document.querySelectorAll('.nspp-current-toggle').forEach(function (cb) {
        var target = document.querySelector(cb.dataset.target);
        if (!target) {
            return;
        }
        function sync() {
            target.disabled = cb.checked;
            if (cb.checked) {
                target.value = '';
            }
        }
        cb.addEventListener('change', sync);
        sync();
    });
}

// Turns a "<div class="nspp-tag-input">" block into a chip-style multi-value
// input (e.g. Project Team Members): typed values become removable chips,
// joined back into a single comma-separated hidden input for form submission.
function nsppInitTagInputs() {
    document.querySelectorAll('.nspp-tag-input').forEach(function (wrap) {
        if (wrap.dataset.nsppTagInit) {
            return;
        }
        wrap.dataset.nsppTagInit = '1';

        var list = wrap.querySelector('.nspp-tag-list');
        var hidden = wrap.querySelector('.nspp-tag-hidden');
        var text = wrap.querySelector('.nspp-tag-text');
        var addBtn = wrap.querySelector('.nspp-tag-add');
        var members = (hidden.value || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean);

        function render() {
            list.innerHTML = '';
            members.forEach(function (m, i) {
                var chip = document.createElement('span');
                chip.className = 'nspp-hobby-tag';
                chip.appendChild(document.createTextNode(m));
                var x = document.createElement('button');
                x.type = 'button';
                x.className = 'btn btn-sm p-0 ms-1 border-0 bg-transparent text-danger';
                x.innerHTML = '<i class="fa fa-times"></i>';
                x.addEventListener('click', function () {
                    members.splice(i, 1);
                    render();
                });
                chip.appendChild(x);
                list.appendChild(chip);
            });
            hidden.value = members.join(', ');
        }

        function addMember() {
            var v = text.value.trim();
            if (v) {
                members.push(v);
                text.value = '';
                render();
            }
        }

        addBtn.addEventListener('click', addMember);
        text.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                addMember();
            }
        });
        render();
    });
}

// Every sync() registered below, so a tab becoming visible (see the "shown.bs.tab"
// listener at the bottom) can re-run them — a <select> that starts out inside a
// display:none Bootstrap tab-pane (e.g. Employment Details living on a non-default
// "Work Experience" tab) isn't reliably readable/paintable until its tab is shown, so
// the very first sync() at page load can miss the saved value in some browsers.
var _nsppResyncFns = [];

// For any "<select class="nspp-employment-select">" (Employment Status), shows/hides the
// sibling "<div class="nspp-employment-section" data-employment="a,b">" blocks within the
// same form depending on the selected value — e.g. the Internship-only fields, or the
// fields shared by Internship+Job.
function nsppInitEmploymentToggle() {
    document.querySelectorAll('.nspp-employment-select').forEach(function (select) {
        var form = select.closest('form');
        if (!form) {
            return;
        }
        function sync() {
            var value = select.value;
            form.querySelectorAll('.nspp-employment-section').forEach(function (section) {
                var allowed = (section.dataset.employment || '').split(',');
                section.style.display = allowed.indexOf(value) !== -1 ? '' : 'none';
            });
        }
        select.addEventListener('change', sync);
        sync();
        _nsppResyncFns.push(sync);
    });
}

// For any "<select class="nspp-heduc-select">" (Higher Education Local/International):
// - shows/hides sibling "<div class="nspp-heduc-section" data-heduc="local|international">" blocks
// - filters the paired "<select class="nspp-heduc-institute-select">" (University, populated from
//   NORIC-managed nspp.institute records tagged with a data-region on each <option>) down to
//   only the options matching the selected region, resetting the value if it no longer matches.
function nsppInitHigherEducationToggle() {
    document.querySelectorAll('.nspp-heduc-select').forEach(function (select) {
        var form = select.closest('form');
        if (!form) {
            return;
        }
        var instituteSelect = form.querySelector('.nspp-heduc-institute-select');
        function sync() {
            var value = select.value;
            form.querySelectorAll('.nspp-heduc-section').forEach(function (section) {
                section.style.display = section.dataset.heduc === value ? '' : 'none';
            });
            if (instituteSelect) {
                var currentStillValid = false;
                instituteSelect.querySelectorAll('option[value]').forEach(function (opt) {
                    if (!opt.value) {
                        return;
                    }
                    var matches = opt.dataset.region === value;
                    opt.hidden = !matches;
                    opt.disabled = !matches;
                    if (matches && opt.selected) {
                        currentStillValid = true;
                    }
                });
                if (!currentStillValid) {
                    instituteSelect.value = '';
                }
            }
        }
        select.addEventListener('change', sync);
        sync();
        _nsppResyncFns.push(sync);
    });
}

// Bootstrap tabs render every pane into the DOM upfront but keep inactive ones
// display:none — re-run every toggle's sync() the moment its tab becomes visible so a
// saved Employment Status / Local-International value is reflected immediately instead
// of only after the user re-touches the dropdown.
function nsppInitTabResync() {
    document.querySelectorAll('[data-bs-toggle="tab"]').forEach(function (tabLink) {
        tabLink.addEventListener('shown.bs.tab', function () {
            _nsppResyncFns.forEach(function (fn) { fn(); });
        });
    });
}

function nsppPortalInit() {
    nsppInitSidebarToggle();
    nsppInitRichText();
    nsppInitCurrentToggles();
    nsppInitTagInputs();
    nsppInitEmploymentToggle();
    nsppInitHigherEducationToggle();
    nsppInitTabResync();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', nsppPortalInit);
} else {
    nsppPortalInit();
}
