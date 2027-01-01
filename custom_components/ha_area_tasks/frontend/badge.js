// Takes care of the panel in the sidebar: shows the number of overdue tasks, in the same
// way as Home Assistant does for Settings, and the name in the language of the user, and
// hides the panel for users without access. Home Assistant has no official way to do this
// for a custom panel. If its sidebar changes, only this disappears; the server itself
// refuses users without access.
import(new URL("pot.js" + new URL(import.meta.url).search, import.meta.url));
// The paint bucket of the app in the sidebar. An icon that an admin chose stays as it is.
const bucket = (hass, item) => {
  const icon = item.querySelector("ha-icon");
  if (!icon || !globalThis.haAreaTasksPot) return;
  const own = hass.panels["area-tasks"]?.icon !== "mdi:bucket";
  let pot = item.querySelector(".pot");
  icon.style.display = own ? "" : "none";
  if (own) return pot?.remove();
  if (!pot) {
    pot = document.createElement("span");
    pot.className = "pot";
    pot.slot = "start";
    pot.style.cssText = "display:block;width:24px;height:24px";
    pot.innerHTML = globalThis.haAreaTasksPot;
    pot.firstChild.style.cssText = "display:block;width:32px;height:32px;margin:-4px";
    icon.after(pot);
  }
  pot.style.setProperty("--k1", localStorage.getItem("ha-area-tasks-bucket") || "#1f7a78");
};
let names, seenPanels, denied;
const label = async (hass, item) => {
  if (hass.panels !== seenPanels) {
    seenPanels = hass.panels;
    try {
      names = await hass.callWS({ type: "ha_area_tasks/names" });
      denied = false;
    } catch (err) {
      names = undefined;
      denied = err?.code === "no_access";
    }
  }
  item.style.display = denied ? "none" : "";
  const { title, config } = hass.panels["area-tasks"] || {};
  if (!names || !config?.titles) return;
  const { titles } = config;
  const base = (hass.language || "en").split("-")[0];
  // The own name in a language, else the own English name, else the default.
  const name = (own, lang) => own[lang] || own.en || titles[lang];
  // Home Assistant has one title for everyone. Only replace the one set in the app,
  // or the default one; a title that was changed elsewhere stays as it is.
  const set = [names, {}].find((own) => Object.keys(titles).some((l) => name(own, l) === title));
  const text = set ? name(set, base in titles ? base : "en") : title;
  // Change the text itself, because Home Assistant keeps updating the element.
  for (const part of [
    item.querySelector(".item-text"),
    item.parentNode.querySelector('[for="sidebar-panel-area-tasks"]'),
  ])
    for (const node of part?.childNodes || [])
      if (node.nodeType === 3 && node.data.trim() && node.data !== text) node.data = text;
};
const show = () => {
  const root = document.querySelector("home-assistant");
  const hass = root?.hass;
  const item = root?.shadowRoot
    ?.querySelector("home-assistant-main")
    ?.shadowRoot?.querySelector("ha-sidebar")
    ?.shadowRoot?.querySelector("#sidebar-panel-area-tasks");
  if (!hass || !item) return;
  label(hass, item);
  bucket(hass, item);
  const entity = Object.values(hass.entities).find(
    (e) => e.platform === "ha_area_tasks" && e.translation_key === "overdue_tasks",
  );
  const state = hass.states[entity?.entity_id];
  // Only admins see the tasks that are hidden from others, so only they get those counted.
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
