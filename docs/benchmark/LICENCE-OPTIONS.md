# Licence options — for Sohail to choose (not chosen here)

The repo currently has **no licence file**, which means default
copyright: nobody may legally reuse, modify or redistribute the code
or the benchmark, even for research. `CITATION.cff` (repo root) asks
for citation but grants no rights. Picking a licence is Sohail's /
the team's decision — this note only lays out the realistic options
and what each would mean. Nothing below is legal advice.

Two different things may want different licences:

1. **The software** (backend, frontend, mobile, scripts).
2. **The benchmark + docs** (`docs/benchmark/` questions, scorer,
   recorded results; golden fixtures).

Also note what a licence here can never grant: third-party data.
SEC EDGAR filings are public; free price-provider data stays under
the provider's non-display terms (D99) regardless of this repo's
licence, and no raw close is in the repo or the exports.

## Software options

| Option | What it allows | What it requires | Fit |
|---|---|---|---|
| **MIT** | Use, modify, sell, sublicense; minimal friction | Keep copyright + licence notice | Best if the goal is maximum adoption/citation (e.g. other students building on it). No patent grant, no copyleft. |
| **Apache-2.0** | Same permissive use as MIT | Notice + state changes; explicit patent grant and patent-retaliation clause | Best permissive option if the project might attract contributors or a company might adopt it; slightly longer text. |
| **GPL-3.0** | Use/modify/share, including commercially | Derivatives distributed must stay GPL-3.0 with source | Best if the team wants improvements to stay open and nobody to close-source it into a product. Can deter company adoption; mobile app-store distribution needs care. |
| **AGPL-3.0** | Like GPL, plus network use counts as distribution | Anyone offering it as a hosted service must publish their modified source | Strongest "stays open" option for a web service; also the most deterring for adoption. |
| **No licence (status quo)** | Nothing beyond viewing (GitHub terms) | — | Keeps all options open until the team/supervisor decides; blocks legitimate reuse and citation-based adoption meanwhile. |

## Benchmark / data options

| Option | Meaning |
|---|---|
| **CC BY 4.0** | Reuse with attribution — the usual choice for a citable benchmark; pairs with any software licence above. |
| **CC BY-SA 4.0** | Reuse with attribution, derivatives under the same licence — keeps benchmark forks open. |
| **CC0 1.0** | Public-domain dedication; maximum reuse, no attribution legally required (citation still requested via `CITATION.cff`). |
| **Same as software** | One licence for everything; simpler, but content licences (CC) fit questions/docs better than code licences. |

## Points to decide with the licence

- **Team + supervisor agreement**: four authors and IIUI may have
  claims or a policy on FYP intellectual property — confirm before
  publishing under any licence.
- **Name/branding**: a licence does not have to grant the project
  name; MIT/Apache already withhold trademark rights.
- **Warranty**: all options above disclaim warranty — keep that,
  especially because the system is educational and not advice.
- **Where it lands**: chosen SPDX id in `CITATION.cff`, a `LICENSE`
  file at repo root (plus `docs/benchmark/LICENSE` if split), and a
  line in `README.md`. Until then, `CITATION.cff` deliberately has
  no `license:` field.
