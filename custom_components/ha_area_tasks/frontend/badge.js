// Shows the number of overdue tasks at the panel in the sidebar, in the same way
// as Home Assistant does for Settings. Home Assistant has no official way to do
// this for a custom panel. If its sidebar changes, only this badge disappears.
const show = () => {
  const root = document.querySelector("home-assistant");
  const hass = root?.hass;
  const item = root?.shadowRoot
    ?.querySelector("home-assistant-main")
    ?.shadowRoot?.querySelector("ha-sidebar")
    ?.shadowRoot?.querySelector("#sidebar-panel-area-tasks");
  if (!hass || !item) return;
  const entity = Object.values(hass.entities).find(
    (e) => e.platform === "ha_area_tasks" && e.translation_key === "overdue_tasks"
  );
  const state = hass.states[entity?.entity_id];
  // Only admins can open the settings, so only they see those tasks counted.
  const count =
    (Number(state?.state) || 0) +
    (hass.user?.is_admin ? Number(state?.attributes.settings_only) || 0 : 0);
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
