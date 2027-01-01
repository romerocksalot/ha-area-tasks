"""Constants for HA Area Tasks."""

DOMAIN = "ha_area_tasks"
CONF_SIDEBAR_TITLE = "sidebar_title"
PANEL_URL = "area-tasks"
STATIC_URL = "/ha_area_tasks_static"
PHOTO_URL = "/api/ha_area_tasks/photo"
MAX_PHOTO_BYTES = 8_000_000
MAX_PHOTOS = 10
MCP_SERVER = "mcp_server"
MOBILE_APP = "mobile_app"

# Stands for everyone in tasks from before 0.12, when you could not combine names.
TOGETHER = "together"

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

# How often a task comes back, and what the next deadline counts from.
UNIT_WEEK = "week"
UNIT_MONTH = "month"
UNIT_YEAR = "year"
UNITS = [UNIT_WEEK, UNIT_MONTH, UNIT_YEAR]
FROM_DONE = "done"
FROM_DEADLINE = "deadline"
MAX_EVERY = 52

# Alerts for devices: type -> on or off, and the limit. Admins can change them.
DEFAULT_LIMITS = {
    "battery": {"enabled": True, "value": 20},
    "offline": {"enabled": True, "value": 24},
    "humidity": {"enabled": True, "value": 75},
    "co2": {"enabled": False, "value": 1200},
    "cold": {"enabled": False, "value": 5},
    "warm": {"enabled": False, "value": 30},
}


# The languages of the app with its default name. Each language except English has a
# file in frontend/languages and one in translations.
TITLES = {
    "en": "Tasks",
    "nl": "Klussen",
    "de": "Aufgaben",
    "fr": "Tâches",
    "es": "Tareas",
    "it": "Attività",
    "pt": "Tarefas",
    "pl": "Zadania",
    "sv": "Uppgifter",
    "da": "Opgaver",
}


# Areas where high humidity is normal: parts of the name, and whole names.
OUTDOOR = (
    *("garden", "yard", "balcony", "terrace", "patio", "driveway", "greenhouse"),
    *("garage", "shed"),
    *("tuin", "balkon", "terras", "oprit", "schuur", "broeikas"),
    *("garten", "einfahrt", "schuppen", "gewächshaus"),
    *("jardin", "balcon", "allée", "abri de"),
    *("jardín", "balcón", "terraza", "cobertizo", "invernadero", "garaje"),
    *("giardino", "terrazz", "capanno"),
    *("jardim", "varanda", "terraço", "garagem", "estufa"),
    *("ogród", "taras", "garaż", "szopa", "szklarnia"),
    *("trädgård", "uteplats", "växthus"),
    *("altan", "drivhus", "carport"),
)
OUTDOOR_EXACT = ("kas", "serra", "have", "haven", "skur")


def default_title(language: str) -> str:
    """Return the default sidebar title for a language."""
    return TITLES.get(language.split("-")[0], TITLES["en"])
