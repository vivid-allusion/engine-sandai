"""Identity constants. Standard library only.

The TUI imports this module, not ``engine.py``, so reading the provider's
display name never pulls in the provider's SDK.
"""

PROVIDER_NAME = "Sand.ai"
PROVIDER_HOMEPAGE = "https://sand.ai"
PLATFORM = "sandai"
API_KEY_ENV_VAR = "SAND_AI_API_KEY"
API_KEY_PATTERN = r".+"
#: Where the service can be reached and paid for: "global", "china" or both.
SERVICE_REGIONS = ("global",)
#: ISO 3166-1 alpha-2 codes of countries the provider refuses; may be empty.
REFUSED_COUNTRIES: tuple[str, ...] = ()
