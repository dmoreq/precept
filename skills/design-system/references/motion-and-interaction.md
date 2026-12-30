# Motion and Interaction

Reference for `design-system`. Use it when a spec or review touches animation, transitions, hover, or async feedback. Motion answers a question: what changed, where did it come from, or did my action register.

## 1. Frequency Decides Motion

| Use frequency | Decision |
| :--- | :--- |
| Hundreds per day (keyboard shortcut, command palette toggle) | No motion |
| Tens per day (row hover, list navigation) | None, or a color change only |
| Occasional (dropdown, modal, drawer, toast) | Standard transition |
| Rare (first run, success, onboarding) | One authored moment is allowed |

Never animate a keyboard-initiated action. Repetition turns delay into friction.

## 2. Easing and Duration

- Entering or leaving: `ease-out`. Moving on screen: `ease-in-out`. Hover or color: `ease`. Constant motion (progress, marquee): `linear`.
- `ease-in` on UI is a defect: it delays the instant the user watches.
- Keep UI transitions under 300ms. Allowed longer: modal, drawer, sheet, toast (200-500ms).
- Exits run faster than entrances (for example enter 250ms, exit 200ms).
- Store curves and durations as tokens. Do not hand-type near-identical `cubic-bezier` values.

## 3. Physicality

- Never start from `scale(0)`. Start from `scale(0.92)` to `scale(0.97)` with `opacity: 0`.
- A popover, dropdown, or tooltip grows from its trigger: set `transform-origin` to the trigger side. A centered modal keeps `center`.
- Pressable controls give `:active` feedback: `scale(0.97)` over 100-160ms.
- Stagger a group entrance by 30-80ms with non-uniform delays. Stagger never blocks input.

## 4. Interruptibility and Performance

- Use CSS `transition` (or a spring) for UI that can reverse mid-motion: toggles, menus, drags, stacked toasts. `@keyframes` restart from zero and cannot retarget.
- Animate `transform` and `opacity`. Do not animate `width`, `height`, `top`, `left`, `margin`, or `padding`. `clip-path` and a measured accordion height are the exceptions.
- Never write `transition: all`, or a `transition` with no property named.
- Set `transform` on the element itself. Do not drive child transforms through a CSS variable on the parent.

## 5. Input and Accessibility

- Gate hover motion: `@media (hover: hover) and (pointer: fine)`. Touch fires false hovers.
- `prefers-reduced-motion: reduce` means fewer and gentler motion, not zero. Keep opacity and color feedback; remove position change. Match selector specificity of the start and end states.
- A closed overlay that stays mounted needs `visibility: hidden` so it leaves the tab order and cannot be clicked.

## 6. Waiting and Async Feedback

| Wait | Feedback |
| :--- | :--- |
| Under about 1s, or optimistic update | None |
| Content loads into a known layout | Skeleton that matches the final geometry |
| Unknown wait, no detail to show | One honest label (`Working`) |
| Long reasoning with real steps | Show only steps the system reports |

- Never invent phases. A label such as `Searching the web` appears only when the backend reports that step.
- At most one animated focal item per area (one message, card, or panel).
- Rows and cards keep their size across states. Swap text in place instead of adding a line.

## 7. Browser Surfaces

Theme from semantic tokens: `::selection`, `caret-color`, scrollbar color, focus ring, `text-underline-offset`, and `font-variant-numeric: tabular-nums`. An unthemed browser default is a visible seam.

## 8. Gate Tiers

Classify each design-system gate by who may waive it.

| Tier | Meaning | Waiver |
| :--- | :--- | :--- |
| Floor | Correctness, access, honesty, security | None |
| Reflex | A default a model reaches for without a reason (eyebrow, one italic word in a heading, `01/02/03` on non-sequential content, dot-joined meta strings, cream plus serif plus clay on a surface the brief did not set) | Allowed with one written, brief-grounded reason in the review record |
| Finish | Craft detail visible only up close | Never blocks; answer it in the record |

## 9. Mirror Test

Before locking a look for a new product UI, ask: would a neighboring prompt in the same category get this exact palette, layout, and voice? If yes, change at least two axes and name why. `dossier` stays the default for reports and briefs, where it is a legitimate editorial choice.
