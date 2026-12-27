"""Constants for HA Area Tasks."""

DOMAIN = "ha_area_tasks"
CONF_SIDEBAR_TITLE = "sidebar_title"
PANEL_URL = "area-tasks"
STATIC_URL = "/ha_area_tasks_static"
PHOTO_URL = "/api/ha_area_tasks/photo"
MAX_PHOTO_BYTES = 8_000_000

STATUS_IDEA = "idea"
STATUS_MATERIALS = "materials"
STATUS_READY = "ready"
STATUS_IN_PROGRESS = "in_progress"
STATUS_DONE = "done"
STATUSES = [
    STATUS_IDEA,
    STATUS_MATERIALS,
    STATUS_READY,
    STATUS_IN_PROGRESS,
    STATUS_DONE,
]


def default_title(language: str) -> str:
    """Return the default sidebar title for a language."""
    return "Klussen" if language.split("-")[0] == "nl" else "Tasks"
