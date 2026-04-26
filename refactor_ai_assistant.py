import os
import re

INIT_FILE = "addons/addon-dashboard/__init__.py"
ROUTE_FILE = "addons/addon-dashboard/routes/ai_assistant.py"

with open(INIT_FILE, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
extracted_get = []
extracted_post = []
extracted_delete = []

current_method = None
in_target_block = False

i = 0
while i < len(lines):
    line = lines[i]
    
    if line.startswith("    def do_GET(self):"):
        current_method = "GET"
        new_lines.append(line)
        i += 1
        continue
    elif line.startswith("    def do_POST(self):"):
        current_method = "POST"
        new_lines.append(line)
        i += 1
        continue
    elif line.startswith("    def do_DELETE(self):"):
        current_method = "DELETE"
        new_lines.append(line)
        i += 1
        continue
    elif line.startswith("    def "):
        current_method = None

    if current_method:
        # Check if we should insert the hook at the beginning of the method
        # We can insert it after path_part is defined, but let's look for "if path_part"
        pass
        
    if current_method and (
        "elif path_part == \"/api/ai-assistant/" in line or 
        "elif path_part.startswith(\"/api/ai-assistant/" in line or
        "if path_part == \"/api/ai-assistant/" in line or
        "if path_part.startswith(\"/api/ai-assistant/" in line
    ):
        in_target_block = True
        
        # Change elif to if for the extracted file, and remove one indentation level
        clean_line = line[8:]
        if clean_line.startswith("elif "):
            clean_line = "if " + clean_line[5:]
            
        if current_method == "GET":
            extracted_get.append(clean_line)
        elif current_method == "POST":
            extracted_post.append(clean_line)
        elif current_method == "DELETE":
            extracted_delete.append(clean_line)
            
        i += 1
        continue
        
    if in_target_block:
        # If we see a new if/elif/else at the SAME indentation level (8 spaces), the block is over
        if line.startswith("        elif ") or line.startswith("        else:") or (line.startswith("        if ") and not "if path_part == \"/api/ai-assistant" in line):
            in_target_block = False
            new_lines.append(line)
        elif line.startswith("    ") and not line.startswith("        "):
            in_target_block = False
            new_lines.append(line)
        else:
            # We are inside the block, keep extracting
            clean_line = line[8:] if len(line) > 8 else line
            if current_method == "GET":
                extracted_get.append(clean_line)
            elif current_method == "POST":
                extracted_post.append(clean_line)
            elif current_method == "DELETE":
                extracted_delete.append(clean_line)
        i += 1
        continue
        
    new_lines.append(line)
    i += 1

# Now we need to insert the hook in __init__.py at the top of each method
final_lines = []
for line in new_lines:
    final_lines.append(line)
    if line.strip() == "path_part, qparams = _parse_query_params(self.path)":
        # GET method hook
        final_lines.append('        if path_part.startswith("/api/ai-assistant/"):')
        final_lines.append('            from .routes.ai_assistant import handle_ai_assistant_request')
        final_lines.append('            if handle_ai_assistant_request(self, "GET", path_part, qparams):')
        final_lines.append('                return\n')
    elif line.strip() == "path_part = self.path":
        # Could be POST or DELETE
        pass
    
    # We need a more reliable hook insertion for POST and DELETE
    if "def do_POST(self):" in line:
        pass # Wait for path_part
    
    if "path_part = self.path.split('?')[0]" in line:
        # In do_POST
        final_lines.append('        if path_part.startswith("/api/ai-assistant/"):')
        final_lines.append('            from .routes.ai_assistant import handle_ai_assistant_request')
        final_lines.append('            # We will read body in the handler if needed, or we can pass it')
        final_lines.append('            # Let\'s just let handler read the body')
        pass

print("Extracted GET:", len(extracted_get))
print("Extracted POST:", len(extracted_post))
print("Extracted DELETE:", len(extracted_delete))

# Let's generate the ai_assistant.py file
route_content = """import json
from urllib.parse import unquote

def handle_ai_assistant_request(handler, method, path_part, params=None, body=None, client_ip=None):
    \"\"\"
    Gère toutes les requêtes /api/ai-assistant/*
    Retourne True si la requête a été gérée, False sinon.
    \"\"\"
    # Import des fonctions globales nécessaires depuis __init__ pour éviter l'import circulaire
    from ..__init__ import (
        _send_json_response, _send_error_response, _load_addon_module, 
        _logger, _DATA_DIR, _BASE_DIR, _SERVER_START_TIME, handle_request
    )
    
    if method == "GET":
"""
if extracted_get:
    for line in extracted_get:
        route_content += f"        {line}"
else:
    route_content += "        pass\n"

route_content += """
    elif method == "POST":
"""
if extracted_post:
    for line in extracted_post:
        route_content += f"        {line}"
else:
    route_content += "        pass\n"

route_content += """
    elif method == "DELETE":
"""
if extracted_delete:
    for line in extracted_delete:
        route_content += f"        {line}"
else:
    route_content += "        pass\n"

route_content += """
    return False  # Route non reconnue
"""

with open(ROUTE_FILE, "w", encoding="utf-8") as f:
    f.write(route_content)

print(f"Created {ROUTE_FILE}")
