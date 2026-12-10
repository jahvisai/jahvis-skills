# Sample output: jah-task-runner

The report at the end of one task. The project is made up.

```
## Outcome
The cleaning site has a /services page with 4 services and prices, linked from the menu.

## What changed
- app/services/page.tsx : new page, uses the existing Card component
- components/Menu.tsx : added a Services link between Home and Contact
- content/services.json : the 4 services and prices, so they are easy to edit

## Level and checks
Level: 1
- npm run build -> "Compiled successfully", 0 errors
- npm test -> 18 passed, 0 failed
- opened /services in the local preview -> 4 cards, prices shown, menu link works

## Commits
- cleaning-site : 4e1a9c2 on main (pushed)

## Not done (on purpose)
- Photos for each service: none in the project yet.

## Contradictions with the task
- none

## Needs you
- Check the 4 prices in content/services.json. I copied them from the old flyer text in notes.md.
```
