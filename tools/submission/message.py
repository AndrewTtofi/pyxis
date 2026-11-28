import re
m = message.decode("utf-8")
lines = [l for l in m.split("\n") if not re.match(r"\s*(Co-Authored-By:\s*Claude|Claude-Session:|🤖 Generated with|https://claude\.ai/code)", l, re.I)]
m = "\n".join(lines).replace("CLAUDE.md", "README.md").rstrip() + "\n"
return m.encode("utf-8")
