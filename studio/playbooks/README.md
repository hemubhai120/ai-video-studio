# Playbooks (followed by Claude in an interactive Claude Code session)

Mode B "intelligence" steps are done **interactively** by Claude under your
Claude Pro plan — never through a paid API, and scripts never call an LLM.
Each step writes a file into the project folder (data root, outside git); the
tools then validate it (`python3 -m studio check …`).

| Step | Playbook | Output file |
|---|---|---|
| Topic Discovery | `topic_discovery.md` | `projects/_discovery/<date>-topics.json` |
| Brief | `research.md` §1 | `brief.json` |
| Research + verification | `research.md` | `claims.json` (+ `research.md` notes) |
| Angles + hooks | `storytelling.md` §1 | `angles.json` |
| Script + storyboard | `storytelling.md` §2–4 | `storyboard.json` (narration per scene) |
| Publishing metadata | `publishing.md` | `publish.json` |

Ask Claude e.g.: *"Follow studio/playbooks to make a 2-minute Telugu Short about
<topic> in data/projects/<slug>"*, or give it your own full/partial script.
