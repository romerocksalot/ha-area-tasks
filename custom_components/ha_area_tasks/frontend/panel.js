// Panel for HA Area Tasks. It shows index.html in a frame of the same origin, so
// that its styles and its hash navigation stay apart from Home Assistant's own.
// Whether Home Assistant itself was opened with a link to an area or a new task, for
// example from a notification. There is no dashboard to go back to then.
let direct = /[?&](area|new)=/.test(performance.getEntriesByType("navigation")[0]?.name);
class HaAreaTasksPanel extends HTMLElement {
  // A link on a dashboard or in a notification, while the app is already open.
  _link = () => this._tell("haLink");
  // How much room to keep free at the bottom, for the home indicator of a phone.
  _edge = () => {
    const edge = -parseFloat(getComputedStyle(this).marginBottom) || 0;
    this._frame?.contentDocument?.documentElement.style.setProperty("--onder", `${edge}px`);
  };
  set hass(hass) {
    this._hass = hass;
    if (this.isConnected && !this._sub) this._subscribe();
    this._tell("haUpdate");
  }
  get hass() {
    return this._hass;
  }
  set narrow(narrow) {
    this._narrow = narrow;
    this._tell("haUpdate");
  }
  get narrow() {
    return this._narrow;
  }
  set panel(panel) {
    this._panel = panel;
    this._build();
  }
  get version() {
    return this._panel?.config.version;
  }
  connectedCallback() {
    // The parent has no height of its own; Home Assistant pads it for notches. The app
    // covers the padding at the bottom, so that its background reaches the edge.
    this.style.cssText =
      "display:block;height:calc(100dvh - var(--safe-area-inset-top, 0px));margin-bottom:calc(0px - var(--safe-area-inset-bottom, 0px))";
    this._build();
    if (this._hass && !this._sub) this._subscribe();
    window.addEventListener("location-changed", this._link);
    window.addEventListener("resize", this._edge);
  }
  disconnectedCallback() {
    window.removeEventListener("location-changed", this._link);
    window.removeEventListener("resize", this._edge);
    this._sub?.then((stop) => stop()).catch(() => {});
    this._sub = undefined;
  }
  _build() {
    if (this._frame || !this._panel || !this.isConnected) return;
    const frame = document.createElement("iframe");
    frame.title = this._panel.title || "HA Area Tasks";
    frame.style.cssText = "display:block;width:100%;height:100%;border:0";
    // Runs again when Home Assistant puts the panel back on the page.
    frame.addEventListener("load", () => {
      this._edge();
      frame.contentWindow.haStart?.(this);
    });
    frame.src = this._panel.config.page;
    this._frame = frame;
    this.append(frame);
  }
  _subscribe() {
    // The connection subscribes again by itself after a lost connection.
    this._sub = this._hass.connection.subscribeMessage(
      (data) => {
        this.data = data;
        this.error = undefined;
        this._tell("haData");
      },
      { type: "ha_area_tasks/subscribe" },
    );
    this._sub.catch((err) => {
      this._sub = undefined;
      this.error = err;
      this._tell("haData");
    });
  }
  _tell(name) {
    this._frame?.contentWindow?.[name]?.();
  }
  // What a link asks for, such as /area-tasks?area=kitchen&new=1. Works once, so that
  // refreshing the page does not open it again.
  takeLink() {
    const query = new URLSearchParams(location.search);
    if (!query.has("area") && !query.has("new")) return;
    history.replaceState(history.state, "", location.pathname);
    const back = !direct;
    direct = false;
    return { area: query.get("area") || "", isNew: query.has("new"), back };
  }
  toggleMenu() {
    this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
  }
  back() {
    history.back();
  }
  navigate(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }
}
if (!customElements.get("ha-area-tasks-panel"))
  customElements.define("ha-area-tasks-panel", HaAreaTasksPanel);
