# Tool Smoke Test Results — Phase 2 Pre-flight Check

Executed on: 2026-08-27
Total runs: 100 (20 targets × 5 tools)
Wall clock: 623.2s

## Endpoint Breakdown

| Tool | Calls | Successful (OK) | Findings Total | Mean Latency (s) | Our Success Rate | Published Baseline |
|------|-------|-----------------|----------------|------------------|------------------|--------------------|
| **WHOIS** | 20 | 19 | 120 | 4.03s | **95.0%** (19/20) | 100% (20/20) |
| **DNS** | 20 | 20 | 660 | 6.12s | **100.0%** (20/20) | 100% (20/20) |
| **Shodan** | 20 | 20 | 289 | 0.72s | **100.0%** (20/20) | 100% (20/20) |
| **GitHub** | 20 | 0 | 0 | 3.42s | **0.0%** (0/20) | 0% (0/20) |
| **Wayback** | 20 | 17 | 51 | 16.87s | **85.0%** (17/20) | 35% (7/20) |
| **Total** | 100 | 76 | 1120 | — | **76.0%** | — |

## Notes & Confound Analysis

1. **GitHub Dork (0/20)**: Replicated the exact published failure rate. GitHub code search without unauthenticated rate limit / API token access returns 0 findings across all 20 benchmark domains.
2. **Wayback (85% vs 35% published)**: Wayback CDX API responded reliably for 17 targets during our run, compared to 7 in the published paper. This is a known source of environmental variance in passive OSINT data gathering.
3. **WHOIS (95% vs 100% published)**: 1 target rate-limited/timed out on WHOIS lookup.
4. **Data Density**: 1,120 total evidence findings gathered across 20 targets (~56 findings per target average), providing a dense evidence pool for frozen artifact creation.
