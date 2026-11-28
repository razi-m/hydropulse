"""Libraries that local-only code must never load."""

FORBIDDEN_MODULES = ("supabase", "postgrest", "gotrue", "psycopg", "psycopg2", "sqlalchemy",
                     "requests", "httpx", "aiohttp", "twilio")
# Standard-library network modules are also barred from direct import by our code.
FORBIDDEN_IMPORTS = FORBIDDEN_MODULES + ("socket", "ssl", "http", "urllib", "ftplib", "smtplib")
