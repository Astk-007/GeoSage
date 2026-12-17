import re

# Read the template
with open('templates/analysis/survey_analysis.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the script block boundaries
script_start = content.find('{% block scripts %}')
script_end = content.find('{% endblock %}', script_start) + len('{% endblock %}')

if script_start == -1 or script_end == -1:
    print('Script block not found')
    exit(1)

# Read the new script content from a file
with open('new_survey_script.js', 'r', encoding='utf-8') as f:
    new_script_content = f.read()

new_script = '{% block scripts %}\n' + new_script_content + '\n{% endblock %}'

# Replace the script block
content = content[:script_start] + new_script + content[script_end:]

# Write back
with open('templates/analysis/survey_analysis.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('Template updated successfully')