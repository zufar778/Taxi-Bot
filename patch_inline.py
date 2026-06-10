import re

with open(r"d:\Taxi Bot\app\bot\keyboards\inline.py", "r", encoding="utf-8") as f:
    content = f.read()

# Add import
if "from app.utils.i18n import tr" not in content:
    content = content.replace("from aiogram.utils.keyboard import InlineKeyboardBuilder", "from aiogram.utils.keyboard import InlineKeyboardBuilder\nfrom app.utils.i18n import tr")

# Add lang: str = "latin" to defs
def repl_def(m):
    params = m.group(2)
    if "lang" not in params:
        if params.strip():
            new_params = params + ', lang: str = "latin"'
        else:
            new_params = 'lang: str = "latin"'
        return f"def {m.group(1)}({new_params})"
    return m.group(0)

content = re.sub(r'def\s+([a-zA-Z_0-9]+)\s*\(([^)]*)\)', repl_def, content)

# Translate text="Something"
def repl_text(m):
    text = m.group(1)
    if not text.startswith("f\""):
        return f'text=tr("{text}", lang)'
    return m.group(0)

content = re.sub(r'text="([^"]+)"', repl_text, content)

# But wait, there might be text=f"..." which we don't translate or translate differently.
# `trips_list` text is text=f"🚗 {t.car_type} | 🎫 {t.seats_available} bo'sh joy"
content = content.replace('text=f"🚗 {t.car_type} | 🎫 {t.seats_available} bo\'sh joy"', 'text=f"🚗 {t.car_type} | 🎫 {t.seats_available} " + tr("bo\'sh joy", lang)')

with open(r"d:\Taxi Bot\app\bot\keyboards\inline.py", "w", encoding="utf-8") as f:
    f.write(content)
