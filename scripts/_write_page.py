import pathlib, sys

out = pathlib.Path(r'D:\critical-care-alert-platform\src\ccalert\web\prognosis-followup.html')
inp = pathlib.Path(r'D:\critical-care-alert-platform\scripts\_page.html')
out.write_text(inp.read_text(encoding='utf-8'), encoding='utf-8')
print(f'Written {out.stat().st_size} bytes to {out}')
