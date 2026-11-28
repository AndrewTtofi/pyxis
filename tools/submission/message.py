# git filter-repo --message-callback body: `message` (bytes) in, bytes out.
import re

m = message.decode("utf-8")
# 1. Tool credit lines.
m = "\n".join(
    l for l in m.split("\n")
    if not re.match(r"\s*(Co-Authored-By:\s*Claude|Claude-Session:|\U0001F916 Generated with|https://claude\.ai/code)", l, re.I)
)
m = m.replace("CLAUDE.md", "the project notes")
# 2. Subjects of commits that also touched the pitch: say what is left in them.
SUBJECTS = {
    "chore: keep the pitch self-contained and add the submission sync": "docs: tidy links, wording and ignore rules",
    "feat(pitch): roadmap appendix slides (timeline + the GitHub roadmap project board)": "docs(roadmap): link the roadmap project",
    "docs: README, system map, architecture, the project notes and a changelog that match the code": "docs: README, system map, architecture and a changelog that match the code",
    "docs: bring the roadmap, pitch and iOS docs up to date": "docs: bring the roadmap, deploy and iOS docs up to date",
    "docs(pitch): the pitch deck (PowerPoint + PDF) and its sources are part of the repo": "docs: transfer guide and ignore rules",
    "Merge: side-by-side web + iPhone demo video scripts (video kept local)": "Merge: ignore rules for local media",
    "feat(demo): side-by-side web + iPhone demo video, re-recordable in one command": "chore: ignore local media files",
    "docs(transfer): leave the presentation out of the organisers' repo copy": "docs(transfer): the transfer guide",
    "chore: keep the presentation and demo video out of the repo": "chore: ignore local media files",
    "docs(pitch): Q&A prep and fact-check fixes to the deck": "docs: fact-check fixes in the concept and brand narrative",
    "feat(pitch): 4-minute investor deck, 10 slides plus appendix": "test(e2e): quality checks",
    "docs: the full app in README, architecture, demo tour, pitch Q&A, UX audit pass 2, deck slide": "docs: screenshots and UX audit pass 2",
    "docs: pitch narrative with Q&A prep, and the product roadmap": "docs: the product roadmap",
    "docs+feat: pitch deck at /pitch, architecture, demo script, README": "docs: architecture and README",
}
head, _, body = m.partition("\n")
head = SUBJECTS.get(head.strip(), head)
# 3. Body: drop each paragraph or bullet (with its continuation lines) that is about the pitch.
PITCH = re.compile(r"pitch|deck|slide|judge|demo.video|DemoVideo|presentation|speaker notes|Q&A|founder|photo", re.I)
blocks, cur = [], []
for line in body.split("\n"):
    starts = line.strip() == "" or re.match(r"\s*[-*] ", line) or (cur and cur[-1].strip() == "")
    if starts and cur:
        blocks.append(cur)
        cur = []
    cur.append(line)
if cur:
    blocks.append(cur)
body = "\n".join(l for b in blocks if not PITCH.search(" ".join(b)) for l in b)
body = re.sub(r"\n{3,}", "\n\n", body).strip()
m = head.strip() + ("\n\n" + body if body else "") + "\n"
return m.encode("utf-8")
