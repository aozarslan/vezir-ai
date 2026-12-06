# Vezir — a local-first personal AI assistant

Vezir is a personal "cognition layer": persistent memory, a voice interface, a Telegram bridge and a small set of
safe actions, all wrapped around the [Claude Code](https://claude.com/claude-code) CLI. It runs entirely on the
owner's Mac and is built around one rule: **it prepares and proposes; anything that changes state needs explicit owner approval,
and the built-in action engine is limited to a whitelist of reversible actions.**

> 🇹🇷 Kısaca: Claude Code CLI'nin etrafına kurulmuş, yerelde çalışan kişisel AI asistan — hafıza (RAG + bilgi grafiği),
> sesli arayüz, Telegram köprüsü ve yalnızca beyaz listedeki, geri alınabilir eylemler. Kişisel hafıza dizinleri
> bu repoda **bilerek yoktur**.

## Architecture

```
 voice (wake word)      Telegram          browser UI (vezir.html)
        │                  │                      │
        └──────────────────┴──────────┬───────────┘
                                      ▼
                         vezir_router.py  (127.0.0.1 only)
              token auth · Origin/Host check · path boundary · audit log
                  complexity → model routing → `claude -p`
                 ┌────────────┬────────────┼─────────────┬──────────────┐
                 ▼            ▼            ▼             ▼              ▼
            vezir_rag    vezir_graf   vezir_ajanlar  vezir_eylem   vezir_finans_api
          semantic       knowledge    parallel       whitelisted   read-only service
          memory         graph        specialists    safe actions  status
```

| Module | What it does |
|---|---|
| `vezir_router.py` | Local HTTP router bound to loopback. Token authentication, `Origin`/`Host` checks, filesystem boundary, audit log. Routes each request to a model by complexity and executes it through `claude -p`. |
| `vezir_ses.py` | Local voice loop: wake word → router → spoken answer. Offline speech-to-text (Vosk). |
| `vezir_kaydol.py` | Voiceprint enrollment so Vezir only reacts to the owner's voice. |
| `vezir_telegram.py` | Telegram bridge. The first chat to talk to the bot is locked in as owner; every other chat is rejected. |
| `vezir_rag.py` | Semantic memory: indexes notes, projects and conversations into a local vector store (Chroma). |
| `vezir_graf.py` | Relationship graph on top of RAG (person ↔ project ↔ decision ↔ money), stored as local JSON. |
| `vezir_ajanlar.py` | Multi-agent orchestration: split a task, run specialists in parallel, merge the answers. |
| `vezir_ordu.py` | Multi-project task queue with parallel, read-only discovery and planning. |
| `vezir_eylem.py` | Action engine. Whitelist only, reversible "open" actions: no bash, no delete, no send, no money. |
| `vezir_crm.py` | Local CRM / life layer (contacts, opportunities, follow-ups) in JSON. |
| `vezir_goz.py` | Camera vision via Anthropic vision; frames are captured locally and not kept on disk. |
| `vezir_gorsel.py` | Headless-Chrome screenshots so the assistant can verify its own UI. |
| `vezir_finans_api.py` | Read-only status of external services (GET only, tokens stored with 600 permissions). |
| `vezir_sabah.py` | Morning routine: updates the profile and prepares the day's briefing. Prepares drafts, sends nothing. |
| `vezir.html` | Live "orb" interface. |

## Security model

- The router listens on `127.0.0.1` only and requires a token; `Origin` and `Host` headers are validated.
- File access is confined to an allowed root and every call is written to an audit log.
- The action engine is a whitelist of reversible "open" actions — there is no shell, deletion, sending or payment path.
- External-service helpers are GET-only.
- Local state and tokens live in `.vezir_*` files that are git-ignored; nothing secret is stored in this repository.

## Running it (macOS)

Requirements: Python 3.10+, the Claude Code CLI (`claude`), a microphone for the voice loop, and `ffmpeg` for camera vision.

```bash
pip install -r requirements.txt
python3 vezir_router.py          # local router
python3 vezir_ses.py             # optional: voice loop
python3 vezir_telegram.py        # optional: Telegram bridge (needs your own bot token)
```

`deploy/launchd/*.plist.example` shows how the router and the Telegram bridge run as launchd services — replace the
`__VEZIR_DIR__` placeholder with your checkout path.

## Notes

This is a personal project that grew organically; it has no test suite yet. The owner's private memory directories
(notes, school, CRM, journal) are intentionally not part of this repository.
