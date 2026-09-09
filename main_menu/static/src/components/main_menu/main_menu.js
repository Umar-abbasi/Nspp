import { Component, onWillStart, useState, useRef, onMounted } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { WidgetHour } from "@main_menu/components/widget_hour/widget_hour";
import { WidgetAnnouncement } from "@main_menu/components/widget_announcement/widget_announcement";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { rpc } from "@web/core/network/rpc";
import { user } from "@web/core/user";

class MenuAction extends Component {
    static template = "main_menu.MainMenu";
    static components = { WidgetHour, WidgetAnnouncement };
    static props = {
        ...standardActionServiceProps
    };

    setup() {
        this.orm = useService("orm");
        this.menuService = useService("menu");
        this.company = user.activeCompany.id;
        this.searchInput = useRef("searchInput");

        this.state = useState({
            isSearching: false,
            query: "",
            results: [],
            selectedIndex: 0,
        });

        this.apps = this.menuService.getApps()
                        .filter(app => app.xmlid != "main_menu.main_menu_root")
                        .sort((a, b) => a.name.localeCompare(b.name));

        // Flat list of all menus for searching
        this.allMenus = this._getAllMenus(this.menuService.getMenuAsTree("root"));

        onWillStart(async () => {
            try {
                const {showWidgets, announcement, userIsAdmin} = await rpc("/main_menu/announcement", {company_id: this.company});
                this.showWidgets = showWidgets;
                this.announcement = announcement;
                this.userIsAdmin = userIsAdmin;
            } catch (error){
                console.error("Error loading data:", error);
            }
        });

        onMounted(() => {
            window.addEventListener("keydown", this._onWindowKeydown.bind(this));
        });
    }

    _getAllMenus(menu, path = "") {
        let menus = [];
        const currentPath = path ? `${path} / ${menu.name}` : menu.name;
        if (menu.id !== "root" && menu.actionID) {
            menus.push({
                ...menu,
                path: path || "",
            });
        }
        if (menu.childrenTree) {
            for (const child of menu.childrenTree) {
                menus = menus.concat(this._getAllMenus(child, currentPath));
            }
        }
        return menus;
    }

    _onWindowKeydown(ev) {
        if (!this.state.isSearching) {
            // Start searching on any alphanumeric key
            if (ev.key.length === 1 && ev.key.match(/[a-z0-9]/i)) {
                this.state.isSearching = true;
                this.state.query = ev.key;
                this._updateResults();
                // Focus will happen after render
                setTimeout(() => this.searchInput.el?.focus(), 0);
            }
        }
    }

    _onKeydown(ev) {
        if (!this.state.isSearching) return;

        switch (ev.key) {
            case "ArrowDown":
                ev.preventDefault();
                this.state.selectedIndex = (this.state.selectedIndex + 1) % this.state.results.length;
                break;
            case "ArrowUp":
                ev.preventDefault();
                this.state.selectedIndex = (this.state.selectedIndex - 1 + this.state.results.length) % this.state.results.length;
                break;
            case "Enter":
                ev.preventDefault();
                const selected = this.state.results[this.state.selectedIndex];
                if (selected) {
                    this.onClickModule(selected);
                }
                break;
            case "Escape":
                ev.preventDefault();
                this._closeSearch();
                break;
        }
    }

    _onSearchInput(ev) {
        this.state.query = ev.target.value;
        if (this.state.query === "") {
            this._closeSearch();
        } else {
            this._updateResults();
        }
    }

    _updateResults() {
        const query = this.state.query.toLowerCase();
        this.state.results = this.allMenus.filter(menu => 
            menu.name.toLowerCase().includes(query) || 
            (menu.path && menu.path.toLowerCase().includes(query))
        ).slice(0, 10); // Limit results for performance
        this.state.selectedIndex = 0;
    }

    _closeSearch() {
        this.state.isSearching = false;
        this.state.query = "";
        this.state.results = [];
    }

    onClickModule(menu){
        menu && this.menuService.selectMenu(menu);
    }

    get cornerAngle() {
        const angle = 90 + 180 * Math.atan(window.innerHeight / window.innerWidth) / Math.PI;
        return `${angle}deg`;
    }
}

registry.category("actions").add("main_menu.action_open_main_menu", MenuAction);
