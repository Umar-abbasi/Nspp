/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onWillStart, useState } from "@odoo/owl";

export class NsppDashboard extends Component {
    static template = "nspp.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        // Role is never trusted from the client: the server resolves it from the caller's
        // actual group membership (see NsppDashboard._get_role) and echoes it back in the
        // response as data.role, which the template switches on.
        this.role = "";
        this.state = useState({
            loading: true,
            data: null,
            filters: { discipline_id: "", date_from: "", date_to: "" },
        });

        onWillStart(() => this.loadData());
    }

    async loadData() {
        this.state.loading = true;
        this.state.data = await this.orm.call("nspp.dashboard", "get_dashboard_data", [], {
            discipline_id: this.state.filters.discipline_id || false,
            date_from: this.state.filters.date_from || false,
            date_to: this.state.filters.date_to || false,
        });
        this.role = this.state.data.role;
        this.state.loading = false;
    }

    onFilterChange(field, ev) {
        this.state.filters[field] = ev.target.value;
        this.loadData();
    }

    resetFilters() {
        this.state.filters = { discipline_id: "", date_from: "", date_to: "" };
        this.loadData();
    }

    pct(value, max) {
        if (!max) return 0;
        return Math.round((value / max) * 100);
    }

    openStudents(domain) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Students",
            res_model: "nspp.student",
            views: [[false, "list"], [false, "form"]],
            domain: domain || [],
        });
    }

    openModel(model, name, domain) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: model,
            views: [[false, "list"], [false, "form"]],
            domain: domain || [],
        });
    }

    openRecord(model, id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("nspp_dashboard", NsppDashboard);
