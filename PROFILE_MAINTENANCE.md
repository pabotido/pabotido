# Profile maintenance

The profile README uses two self-contained SVGs so the same Retro LED
design works with GitHub's light and dark themes.

| File | Purpose |
| --- | --- |
| `README.md` | Profile layout, featured projects, statistics and links |
| `profile-dark.svg` | Animated dark theme |
| `profile-light.svg` | Animated light theme |
| `check_profile.py` | Offline validation for the profile banner |
| `test_check_profile.py` | Regression tests for the validator |

## Before updating the profile

1. Change both theme SVGs together. Keep matching view boxes, readable
   alternative text and a static fallback appearance.
2. Keep the README's `picture` sources relative to the repository. When
   GitHub caches an older SVG, update the cache version in all three
   banner URLs (for example `?v=wave3`).
3. Run the validation tool from the repository root. It requires Python
   3.10 or later and has no third-party dependencies.

   ```bash
   python3 check_profile.py
   python3 -m unittest -v test_check_profile
   ```

4. Preview the README on GitHub in both appearance modes. Check the
   LED wave and avatar scanline, and confirm the selected project links
   still lead to the right repositories.

The validator catches missing local banner files, malformed SVGs,
missing internal SVG references, inconsistent theme view boxes and
missing SVG animation, duplicate theme sources and fallback image mismatches. It does not test GitHub's rendering behavior or
availability of external statistics services, so visual checks remain
important.

## Updating featured projects

Keep project descriptions factual and identify work in development.
Update technology labels when the implementation changes. Use native
GitHub pinned repositories for the same selected projects.
