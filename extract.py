import re

with open("addons/addon-dashboard/__init__.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

def extract_routes(lines, method_name, prefix, output):
    in_method = False
    in_target_block = False
    block_lines = []
    new_lines = []
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        if line.startswith(f"    def {method_name}(self):"):
            in_method = True
            new_lines.append(line)
            i += 1
            continue
            
        if in_method and line.startswith("    def "):
            in_method = False
            
        if in_method:
            # Check if this is an ai-assistant route
            if "elif path_part == \"/api/ai-assistant/" in line or "elif path_part.startswith(\"/api/ai-assistant/\"" in line:
                in_target_block = True
                block_lines.append(line)
                i += 1
                continue
            
            # If we are in a block and we hit another elif or else at the same indentation level
            if in_target_block:
                if line.startswith("        elif ") or line.startswith("        else:") or line.startswith("        if "):
                    in_target_block = False
                    new_lines.append(line)
                else:
                    block_lines.append(line)
                i += 1
                continue
                
        new_lines.append(line)
        i += 1
        
    return new_lines, block_lines

# Read original
lines1, get_blocks = extract_routes(lines, "do_GET", "/api/ai-assistant/", [])
lines2, post_blocks = extract_routes(lines1, "do_POST", "/api/ai-assistant/", [])
lines3, delete_blocks = extract_routes(lines2, "do_DELETE", "/api/ai-assistant/", [])

with open("get_blocks.txt", "w", encoding="utf-8") as f:
    f.writelines(get_blocks)

with open("post_blocks.txt", "w", encoding="utf-8") as f:
    f.writelines(post_blocks)

with open("delete_blocks.txt", "w", encoding="utf-8") as f:
    f.writelines(delete_blocks)
