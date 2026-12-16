"""build_review.py - assembles REVIEW.md from review_text.txt and tables/*.md (system Python)."""
import os, re
R = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(R, 'review_text.txt'), encoding='utf-8').read()
for key in re.findall(r'\{\{(\w+)\}\}', s):
    s = s.replace('{{%s}}' % key, open(os.path.join(R, 'tables', key + '.md'), encoding='utf-8').read().rstrip('\n'))
open(os.path.join(R, 'REVIEW.md'), 'w', encoding='utf-8').write(s)
print('REVIEW.md', len(s.splitlines()), 'lines')
