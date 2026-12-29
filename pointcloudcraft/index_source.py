"""Generate local source links. Candidate dispatch references are not coverage claims."""
import json
import re
from collections import defaultdict
from recover import SRC, sections

def index():
    tools = json.loads((SRC/'mcp/app-tools.json').read_text())
    names = {t['name'] for t in tools}
    hits = defaultdict(list)
    symbols = []
    outputs = ['# 3DSRE source map', '',
               'Generated labels describe the dominant code in each section. Sections share scope and run in order.', '',
               '## Desktop and MCP', '',
               '- [Main process](main.js)', '- [Bridge](preload.js)', '- [MCP transport](mcp/3dsre-mcp.js)',
               '- [HTML and styles](web/index.html)', '- [Tool schemas](mcp/app-tools.json)', '', '## Renderer', '']
    dispatch = re.compile(r'(?:\bcase\s+"|\bCe\.|\be\s*===\s*")([a-z][a-z0-9_]*)\b')
    decl = re.compile(r'^(?:async )?function ([\w$]+)\(')
    for p in sections():
        rel = p.relative_to(SRC)
        outputs.append(f'- [{p.stem}]({rel})')
        for line_no,line in enumerate(p.read_text().splitlines(),1):
            link=f'{rel}#L{line_no}'
            match=decl.match(line)
            if match:
                symbols.append((match[1],link))
            for name in set(dispatch.findall(line)) & names:
                hits[name].append(link)
    outputs+=['','## MCP tool references','',
              'Matches use case labels, tool table properties and string comparisons. Dynamic registrations can be missed.','']
    for name in sorted(names):
        refs=' · '.join(f'[{i}]({url})' for i,url in enumerate(hits.get(name,[]),1))
        outputs.append(f'- **{name}** {refs or "— see tool schema"}')
    outputs+=['','## Function declarations','']
    for name,link in sorted(symbols):
        outputs.append(f'- [{name}]({link})')
    (SRC/'INDEX.md').write_text('\n'.join(outputs)+'\n')
    print(f'Indexed {len(names)} tool names, {len(hits)} with references and {len(symbols)} function declaration candidates')

if __name__=='__main__':
    index()
