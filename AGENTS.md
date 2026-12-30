# KiranaPulse Mesh

Read [build status](docs/build-status.md) for the current checkpoint and requirements added after the build-plan PDF.

Read README.md before implementing a milestone. Work through one complete vertical slice at a time and record the commands that verify it.

Protect customer data on supplier routes and streams. Use database transactions for reservations and monetary changes. Keep actual credentials and pilot data outside Git.

---

# AGENTS: Swarm Coordination & File Ownership Matrix

## Swarm Topology (5 Specialized Agents)

| Agent ID | Role | Owned Files (EXCLUSIVE WRITE LOCK) | Depends On |
| --- | --- | --- | --- |
| **A1-Data** | DB Seed & Config | `database/seed.sql`, `compose.yml`, `.env.example`, `apps/web/.env.example` | None (Start first) |
| **A2-Backend** | FastAPI Demo & TTL | `apps/api/demo.py` (new), `apps/api/main.py`, `apps/api/relay.py`, `apps/api/relay_worker.py` | A1-Data env names |
| **A3-ProxyAuth** | Next.js Demo Auth & Allowlist | `apps/web/app/api/session/demo/route.ts` (new), `apps/web/app/api/mesh/[...parts]/route.ts` | A2-Backend route paths |
| **A4-Frontend** | Demo UI, Tour, Presets & Helpers | `apps/web/app/components/DemoControlBar.tsx` (new), `apps/web/app/components/DemoTourBanner.tsx` (new), `apps/web/app/demo.css` (new), `apps/web/app/layout.tsx`, `apps/web/app/page.tsx`, `apps/web/app/workspace/workspace-client.tsx` | A3-ProxyAuth contracts |
| **A5-QA** | Verification & Smoke Tests | `scripts/test-demo-mode.py` (new), `docs/build-status.md` | A1–A4 complete |

## Strict Rules for All Agents
1. **No Cross-Lane Edits:** Edit only files listed in your lane.
2. **Idempotency First:** `database/seed.sql` must remain safely re-runnable (`ON CONFLICT DO UPDATE`).
3. **Zero Silent Failures:** Every API call in `DemoControlBar` and `/partner` presets must surface HTTP status + backend error message in UI state.
4. **No Fake Success:** Never stub `packet_verification.py` in the frontend; presets must execute real HTTP calls through `/api/mesh/*` -> FastAPI -> `verify_packet(...)`.
5. **Commit Discipline:** Group changes cleanly by lane (`[A1]`, `[A2]`, `[A3]`, `[A4]`, `[A5]`).

## Execution Order
- **Wave 1 (Parallel):** `A1-Data` + `A2-Backend` + `A3-ProxyAuth`.
- **Wave 2:** `A4-Frontend`.
- **Wave 3:** `A5-QA`.
