# HA Area Tasks

Household tasks per Home Assistant area, for everyone in the house. The panel in the sidebar shows all tasks in one overview, with filters.

- Areas, icons, people and devices come straight from Home Assistant.
- Every task shows who created it and when, and who is working on it right now. This follows from the Home Assistant login.
- Changes appear immediately on every open screen.
- Shopping list with the materials for all tasks.
- Deadline, priority, photos and notes per task. The number of overdue tasks shows in the sidebar. Paint colour, floor and bulbs per area.
- Devices that need attention (low battery, unreachable, humidity, CO2, temperature) can be turned into a task. Admins see these, and tasks about Home Assistant itself, in the settings of the panel.
- Dutch and English. Background colours can follow your Home Assistant theme. The settings are visible to admins only.
- Sensors for the number of open tasks, tasks in progress and overdue tasks.

HA Area Tasks reads your devices but never switches anything.

## Installation

Requires Home Assistant 2026.12 or newer.

**HACS:** add this repository as a custom repository (type: integration), download it and restart Home Assistant.

**Manual:** copy `custom_components/ha_area_tasks` to the `custom_components` folder in your configuration folder and restart Home Assistant.

Then go to Settings > Devices & services > Add integration > **HA Area Tasks**.

## Data

Tasks are stored in `.storage/ha_area_tasks` and photos in `ha_area_tasks/photos`, both in your configuration folder and therefore part of a Home Assistant backup. They stay there when you remove the integration.

Every user who can log in to Home Assistant can see and change all tasks.
