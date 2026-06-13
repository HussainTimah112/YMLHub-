1:# Light/Dark Swap Consistency

- **establish light palette tokens** – Extend the `<style>` block in `[templates/base/base.html](templates/base/base.html)` with `--bg-light`, `--surface-light`, `--surface-alt-light`, `--text-primary-light`, `--text-secondary-light` so the default theme uses these values whenever `html` lacks the `.dark` class.
- **flip neutral classes** – Add `html:not(.dark)` selectors for `text-gray-*`, `bg-gray-*`, `.border-*`, and `[data-feather]` so cards, the sidebar, and empty sections render crisp white backgrounds with dark text instead of the lingering blue/gray palette when light mode is active.
- **update key templates** – Replace hard-coded `bg-gray-*`/`text-gray-*` classes in landing, dashboards, student views, and course templates with context-aware pairs like `bg-white dark:bg[#0d0f12]` plus `text-gray-900 dark:text-white`, so the swap is uniform across actors and cards.
- **validate the toggle** – Manually flip between light/dark on landing/dashboard, confirm cards/sidbars respect the tokens, and run `read_lints` on the modified templates.

