# Name collision review: "BILLY"

A basic review done before the first public release. **This is not a trademark clearance**, and nothing here
claims the name is available.

## Findings

| Area | Observation | Risk for this project |
|---|---|---|
| Agent Skills ecosystem | A web search (December 2026) found no Agent Skills or Claude Code project named "billy". The results were generic awesome-lists. | Low |
| Retail | "BILLY" is the name of a very well-known IKEA bookcase line. | Different goods and services, but a famous mark. Avoid any furniture or bookshelf imagery. |
| Software | "Billy" is the name of a Danish accounting/invoicing SaaS. The word also appears in many unrelated small GitHub repositories. | Moderate: same broad "software" space and a bill/finance connotation. Search engines will be crowded. |
| Package registries | Not checked against PyPI or npm, because BILLY does not publish packages. | Revisit before publishing any package. |

## Recommendation

BILLY is usable as a working name for a GitHub repository. It is weak for discoverability and carries some confusion risk with an
existing billing product. Before investing in a logo, domain or packages, consider:

- **Keel Skills**: engineering stability, short, neutral.
- **Plumbline**: verifying that work is true and correct.
- **Rigor**: matches the verification-first positioning.
- **Skillforge**: descriptive, but a common term.

Have a professional trademark search done for the chosen jurisdictions before any commercial use. The name is centralised in
`branding.json`, so tools and generated files pick up a change. Prose docs need a search-and-replace.
