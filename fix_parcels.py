import re

with open('routes/parcels.py', 'r') as f:
    content = f.read()

# Find the function start and end
start_marker = '@surveys_bp.route("/api/surveys/create-and-analyze", methods=["POST"])'
end_marker = 'return redirect(url_for(\n        "analysis.analysis_detail", analysis_id=analysis.id))'

start_idx = content.find(start_marker)
if start_idx == -1:
    print("Start marker not found")
    exit(1)

end_idx = content.find(end_marker, start_idx)
if end_idx == -1:
    print("End marker not found")
    exit(1)

end_idx += len(end_marker)

print(f"Found function from {start_idx} to {end_idx}")

# Read new function from file
with open('new_function.txt', 'r', encoding='utf-8') as f:
    new_function = f.read()

# Replace
new_content = content[:start_idx] + new_function + content[end_idx:]

with open('routes/parcels.py', 'w') as f:
    f.write(new_content)

print('Function replaced successfully')