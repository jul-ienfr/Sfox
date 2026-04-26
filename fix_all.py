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
has_inserted_get = False
has_inserted_post = False
has_inserted_delete = False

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

    if current_method == "GET" and not has_inserted_get and "path_part, qparams = _parse_query_params(self.path)" in line:
        new_lines.append(line)
        new_lines.append('        if path_part.startswith("/api/ai-assistant/"):')
        new_lines.append('            from .routes.ai_assistant import handle_ai_assistant_request')
        new_lines.append('            if handle_ai_assistant_request(self, "GET", path_part, qparams):')
        new_lines.append('                return\n')
        has_inserted_get = True
        i += 1
        continue
        
    if current_method == "POST" and not has_inserted_post and ("path_part = self.path" in line or "path_part = self.path.split('?')[0]" in line):
        new_lines.append(line)
        new_lines.append('        if path_part.startswith("/api/ai-assistant/"):')
        new_lines.append('            from .routes.ai_assistant import handle_ai_assistant_request')
        new_lines.append('            # body reading can be done inside or passed, but since it depends on content type, pass None')
        new_lines.append('            if handle_ai_assistant_request(self, "POST", path_part, None, None, self.client_address[0]):')
        new_lines.append('                return\n')
        has_inserted_post = True
        i += 1
        continue
        
    if current_method == "DELETE" and not has_inserted_delete and ("path_part = self.path" in line or "path_part = self.path.split('?')[0]" in line):
        new_lines.append(line)
        new_lines.append('        if path_part.startswith("/api/ai-assistant/"):')
        new_lines.append('            from .routes.ai_assistant import handle_ai_assistant_request')
        new_lines.append('            if handle_ai_assistant_request(self, "DELETE", path_part):')
        new_lines.append('                return\n')
        has_inserted_delete = True
        i += 1
        continue

    # Block extraction
    if current_method and (
        "elif path_part == \"/api/ai-assistant/" in line or 
        "elif path_part.startswith(\"/api/ai-assistant/" in line or
        "if path_part == \"/api/ai-assistant/" in line or
        "if path_part.startswith(\"/api/ai-assistant/" in line
    ):
        in_target_block = True
        
        # Keep elif or if depending on whether it's the first element in the extracted list
        clean_line = line[8:]
        
        if current_method == "GET":
            if not extracted_get:
                clean_line = clean_line.replace("elif ", "if ", 1)
            extracted_get.append(clean_line)
        elif current_method == "POST":
            if not extracted_post:
                clean_line = clean_line.replace("elif ", "if ", 1)
            extracted_post.append(clean_line)
        elif current_method == "DELETE":
            if not extracted_delete:
                clean_line = clean_line.replace("elif ", "if ", 1)
            extracted_delete.append(clean_line)
            
        i += 1
        continue
        
    if in_target_block:
        # Check if the block ends
        if line.startswith("        elif ") or line.startswith("        else:") or (line.startswith("        if ") and not "/api/ai-assistant/" in line):
            in_target_block = False
            # Before appending to new_lines, if the line is "elif", and we just removed a chunk, 
            # does it need to become "if"? Well, we inserted our hook at the top, so "elif" in the original code is fine, 
            # wait, if the original code had "if health", then "elif ai", then "elif something_else", 
            # if we remove "elif ai", then "elif something_else" naturally follows "if health". It's perfect.
            new_lines.append(line)
        elif line.startswith("    ") and not line.startswith("        "):
            in_target_block = False
            new_lines.append(line)
        else:
            # Still in block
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

# Generate the ai_assistant.py file
route_content = """import json
from urllib.parse import unquote

def handle_ai_assistant_request(self, method, path_part, params=None, body=None, client_ip=None):
    \"\"\"
    Gère toutes les requêtes /api/ai-assistant/*
    Retourne True si la requête a été gérée, False sinon.
    \"\"\"
    from ..__init__ import (
        _send_json_response, _send_error_response, _load_addon_module, 
        _logger, _DATA_DIR, _BASE_DIR, _SERVER_START_TIME, _check_rate_limit,
        _parse_multipart_form_data
    )
    
    if method == "GET":
"""
if extracted_get:
    for line in extracted_get:
        route_content += f"        {line}"
    route_content += "        return True\n"
else:
    route_content += "        pass\n"

route_content += """
    elif method == "POST":
"""
if extracted_post:
    for line in extracted_post:
        route_content += f"        {line}"
    route_content += "        return True\n"
else:
    route_content += "        pass\n"

route_content += """
    elif method == "DELETE":
"""
if extracted_delete:
    for line in extracted_delete:
        route_content += f"        {line}"
    route_content += "        return True\n"
else:
    route_content += "        pass\n"

route_content += """
    return False  # Route non reconnue
"""

with open(ROUTE_FILE, "w", encoding="utf-8") as f:
    f.write(route_content)

with open(INIT_FILE, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print(f"Refactor complete!")
