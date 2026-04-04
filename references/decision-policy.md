# Decision Policy

The v1 operator is intentionally simple and transparent.

## Discovery

- Prefer live model discovery over hardcoded defaults.
- Use a classified task profile to choose an initial category and keyword set.
- Rank candidates by category fit, keyword fit, and available pricing.

## Pricing and safety

- Pull pricing when available and store it in the session.
- Default to a cheaper credible probe candidate when discovery returns multiple options.
- Require confirmation before expensive final runs or when a stated budget would likely be exceeded.

## Probe and refinement

- Reduce common cost levers for probes such as `num_images`, `duration`, and `resolution`.
- Keep refinement user-driven. Feedback is stored in the session and can be combined with model reconsideration.
- If a synchronous probe produces no obvious media payload, mark it for reconsideration instead of silently proceeding.
