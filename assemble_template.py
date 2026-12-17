import re

# Read the current template
with open('templates/analysis/survey_analysis.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Read all parts
with open('content_part1.txt', 'r', encoding='utf-8') as f:
    content_part1 = f.read()
with open('content_part2.txt', 'r', encoding='utf-8') as f:
    content_part2 = f.read()
with open('content_part3.txt', 'r', encoding='utf-8') as f:
    content_part3 = f.read()
with open('scripts_part1.txt', 'r', encoding='utf-8') as f:
    scripts_part1 = f.read()
with open('scripts_part2.txt', 'r', encoding='utf-8') as f:
    scripts_part2 = f.read()
with open('scripts_part3.txt', 'r', encoding='utf-8') as f:
    scripts_part3 = f.read()
with open('scripts_part4.txt', 'r', encoding='utf-8') as f:
    scripts_part4 = f.read()

# Combine content parts
NEW_CONTENT = content_part1 + '\n' + content_part2 + '\n' + content_part3

# Combine scripts parts
NEW_SCRIPTS = scripts_part1 + '\n' + scripts_part2 + '\n' + scripts_part3 + '\n' + scripts_part4

# Replace content block
content = re.sub(r'\{% block content %\}.*?\{% endblock %\}(?=\s*\{% block scripts %)', NEW_CONTENT, content, flags=re.DOTALL)

# Replace scripts block
content = re.sub(r'\{% block scripts %\}.*?\{% endblock %\}', NEW_SCRIPTS, content, flags=re.DOTALL)

# Write back
with open('templates/analysis/survey_analysis.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('Template updated successfully')