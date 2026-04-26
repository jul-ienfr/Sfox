import re

with open("addons/addon-dashboard/__init__.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
skip_mode = False
method = None

for line in lines:
    if line.startswith("    def do_GET(self):"):
        method = "GET"
    elif line.startswith("    def do_POST(self):"):
        method = "POST"
    elif line.startswith("    def do_DELETE(self):"):
        method = "DELETE"
    elif line.startswith("    def "):
        method = None

    if method and re.match(r'^        elif path_part( == |\.startswith\()"/api/ai-assistant/', line):
        skip_mode = True
        # add the delegation block only ONCE per method, right after path_part is defined, 
        # but here we are replacing the FIRST occurrence of elif path_part == "/api/ai-assistant/..."
        # Actually it's better to put it at the very top of the routing (right after /api/health or something).
        continue
        
    if skip_mode:
        if line.startswith("        elif ") or line.startswith("        else:") or (line.startswith("        if ") and not "/api/ai-assistant/" in line):
            skip_mode = False
            new_lines.append(line)
        elif line.startswith("    ") and not line.startswith("        "):
            skip_mode = False
            new_lines.append(line)
        continue
        
    new_lines.append(line)

with open("addons/addon-dashboard/__init__.py.tmp", "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Done stripping AI assistant routes")
