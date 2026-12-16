import os

# app.confluence reads its settings at import time.
for key, value in {
    "CONF_URL": "https://confluence.test/wiki",
    "CONF_EMAIL": "bot@example.com",
    "CONF_TOKEN": "token",
    "CONF_SPACE": "OPS",
    "CONF_PARENT_ID": "1",
}.items():
    os.environ.setdefault(key, value)
