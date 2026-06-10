import os
import glob
import re

handlers_dir = r"d:\Taxi Bot\app\bot\handlers"

for filepath in glob.glob(os.path.join(handlers_dir, "*.py")):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Replace `lang = "uz-Latn"` with `lang = user.language if user else "latin"`
    new_content = content.replace('lang = "uz-Latn"', 'lang = user.language if user else "latin"')
    
    # Check if there's any remaining `"uz-Latn"` that might be passed directly, e.g. `tr("...", "uz-Latn")`
    new_content = new_content.replace('"uz-Latn"', 'lang')
    
    if new_content != content:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Patched {filepath}")
