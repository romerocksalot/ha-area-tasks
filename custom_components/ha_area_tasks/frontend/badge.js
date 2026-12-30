// Shows two things at the panel in the sidebar: the number of overdue tasks, in the
// same way as Home Assistant does for Settings, and the name in the language of the
// user. Home Assistant has no official way to do this for a custom panel. If its
// sidebar changes, only these two things disappear.
let names, seenPanels, language;
const label = async (hass, item) => {
  if (hass.panels !== seenPanels) {
    seenPanels = hass.panels;
    try {
      names = await hass.callWS({ type: "ha_area_tasks/names" });
      language = (await hass.callWS({ type: "frontend/get_user_data", key: "ha_area_tasks" })).value
        ?.language;
    } catch {
      names = undefined;
    }
  }
  if (!names) return;
  const own = ["nl", "en"].includes(language) ? language : hass.language;
  const lang = own?.split("-")[0] === "nl" ? "nl" : "en";
  // Home Assistant has one title for everyone. Only replace the one set in the app,
  // or the default one; a title that was changed elsewhere stays as it is.
  const title = hass.panels["area-tasks"]?.title;
  const standard = { nl: "Klussen", en: "Tasks" };
  const set = [names, standard].find((n) => title && Object.values(n).includes(title));
  const text = set?.[lang] || title;
  // Change the text itself, because Home Assistant keeps updating the element.
  for (const part of [
    item.querySelector(".item-text"),
    item.parentNode.querySelector('[for="sidebar-panel-area-tasks"]'),
  ])
    for (const node of part?.childNodes || [])
      if (node.nodeType === 3 && node.data.trim() && node.data !== text) node.data = text;
};
// The panel tells when someone picks another language in the app.
window.addEventListener("ha-area-tasks-language", () => (seenPanels = undefined));
const show = () => {
  const root = document.querySelector("home-assistant");
  const hass = root?.hass;
  const item = root?.shadowRoot
    ?.querySelector("home-assistant-main")
    ?.shadowRoot?.querySelector("ha-sidebar")
    ?.shadowRoot?.querySelector("#sidebar-panel-area-tasks");
  if (!hass || !item) return;
  label(hass, item);
  const entity = Object.values(hass.entities).find(
    (e) => e.platform === "ha_area_tasks" && e.translation_key === "overdue_tasks",
  );
  const state = hass.states[entity?.entity_id];
  // Only admins see the tasks about Home Assistant itself, so only they get those counted.
  const count =
    (Number(state?.state) || 0) + (hass.user?.is_admin ? Number(state?.attributes.settings_only) || 0 : 0);
  let badges = item.querySelectorAll(".badge");
  if (!count) {
    badges.forEach((badge) => badge.remove());
    return;
  }
  if (!badges.length) {
    // One for the narrow sidebar (on the icon) and one for the wide sidebar.
    for (const slot of ["start", "end"]) {
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.slot = slot;
      // Home Assistant only places this one next to its built-in icons.
      if (slot === "start")
        badge.style.cssText =
          "position:absolute;top:var(--ha-space-1,4px);left:26px;padding:0 var(--ha-space-1,4px);" +
          "border-radius:var(--ha-border-radius-md,8px);font-size:.65em;line-height:var(--ha-line-height-expanded,1.6)";
      item.append(badge);
    }
    badges = item.querySelectorAll(".badge");
  }
  badges.forEach((badge) => {
    if (badge.textContent !== String(count)) badge.textContent = count;
  });
};
setInterval(show, 1000);
