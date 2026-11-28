# AI Attribution (AIA)

This project uses the [AI Attribution (AIA)](https://aiattribution.github.io)
standard to disclose how AI was involved in each commit.

## Statement used for this project

Full form:

```
AIA Primarily AI, Stylistic edits, Content edits, New content, Human-initiated, Reviewed, <interface> <model> <effort> v1.0
```

Abbreviated form (what actually goes in commit bodies):

```
AIA PAI SeCeNc Hin R <interface> <model> <effort> v1.0
```

| Segment | Meaning |
|---|---|
| `PAI` | Primarily AI |
| `Se` | Stylistic edits |
| `Ce` | Content edits |
| `Nc` | New content |
| `Hin` | Human-initiated |
| `R` | Reviewed |
| `v1.0` | AIA spec version |

`<interface>`, `<model>`, and `<effort>` describe the session that did the
work — e.g. `Claude Code Web`, `Sonnet 5`, `Medium`. **Fill these in for the
session doing the commit; don't copy a stale value from a past commit.** The
interface, model, and effort tier all change release to release — unlike a
branch name, this line is meant to stay accurate indefinitely, so each
commit states what was actually used for it.

Worked example (illustrative only — substitute your session's actual
interface/model/effort):

```
AIA PAI SeCeNc Hin R Claude Code Web Sonnet 5 Medium v1.0
```

## How it's applied

Every commit where Claude authored or materially edited the content
includes this statement in the commit body, followed by attribution
trailers:

```
<commit subject>

<commit body>

AIA PAI SeCeNc Hin R <interface> <model> <effort> v1.0

Vibe-Coder: <human name> <<human email>>
Co-authored-by: <human name> <<human email>>
```

This is a separate rule from the session-URL rule in CLAUDE.md: the AIA
line and trailers are required, but a `claude.ai/code/session_...` URL is
never included anywhere in a commit — not in the body, not as a footer.
