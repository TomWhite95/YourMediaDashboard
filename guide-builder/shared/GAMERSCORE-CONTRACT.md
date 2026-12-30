# Universal Gamerscore contract — v1

Any HTML game guide can report custom Gamerscore to your dashboard,
**regardless of its number of objectives or internal storage structure**.
This is custom guide Gamerscore, not official Xbox Live score.

## Minimum contract — one value every time an objective changes

Inside your guide's existing JavaScript, after recalculating earned G:

```javascript
const payload = {
  earned: 25.5,   // actual current points earned, number, not text
  total: 1000    // maximum points, number, not text
};
localStorage.setItem('gamerscore', JSON.stringify(payload));
```

The dashboard intercepts `localStorage.setItem()` in uploaded HTML and saves
the value under that guide, then automatically syncs earned/total to My Games
and the friends leaderboard. Use the **key literally `gamerscore`**. For
new projects the longer key `media-dashboard-gamerscore-v1` is also supported.
Use numeric values (whole or up to three decimal places). A guide with no
Gamerscore should not publish this key.

## Recommended contract — individual achievements and dates

```javascript
const payload = {
  earned: 25.5,
  total: 1000,
  objectives: {completed: 2, total: 1041},
  achievements: [
    {id: 'award-001', title: 'First delivery', points: 0.5,
     earnedAt: '2026-11-02T18:30:00Z'},
    {id: 'award-002', title: 'Across the border', points: 25,
     earnedAt: '2026-11-02T19:10:00Z'}
  ]
};
localStorage.setItem('gamerscore', JSON.stringify(payload));
```

Send a **current snapshot** of earned achievements (not a growing event log).
If your page shows a percentage, round it **down** (`Math.floor`), as the dashboard does.
Then both show the same number, and 100% only ever means finished.

You can list all objectives and mark unearned ones with `earned: false`; the
feed will only include earned entries. Objective IDs must remain unchanged
between loads or the dashboard will see a new achievement.
`earnedAt` must be an ISO 8601 timestamp with a timezone (e.g., `Z`). If you
never recorded the original time, omit the field: old achievements will show
“Date not recorded” rather than invent a date. Future newly checked objectives
are timestamped automatically by the dashboard if not provided.

`achievements` is optional. If omitted, the Gamerscore total still syncs, but
there is no individual achievement feed for that guide. To keep the feed
correct, publish a *full current snapshot*, not only the achievement that
was just ticked. No assumption is made about the number of objectives.

### Alternative one-call API

```javascript
window.MediaDashboardGamerscore?.publish(payload);
```

This is available when the HTML is opened **inside the Media Dashboard**. It
writes the same state and triggers the same sync without needing a separate
JSON file. Outside the dashboard, keep the `localStorage` call for offline use.
The adapter supports `localStorage.setItem` and `window.localStorage.setItem`
in standard HTML and external `.js` files. Its storage is isolated per guide.

## Copy-paste instruction for generating future HTML guides

> Include built-in custom Gamerscore support. Whenever checked objectives or
> progress change, recompute the live score from the guide's own state and
> persist `localStorage.setItem('gamerscore', JSON.stringify({earned, total,
> objectives: {completed, total}, achievements}))`. Use numeric earned/total
> scores, stable objective IDs, titles and numeric points; include only earned
> objectives in the achievements array, with their original ISO `earnedAt`
> timestamps when known. Re-publish the complete snapshot when the HTML
> first loads and on every checkbox change/import/reset. Don't invent
> achievement dates or assume a fixed number of objectives.

## Troubleshooting

1. Check that Achievements is switched on in the dashboard's Settings.
2. Open the HTML guide using the dashboard's **Open guide** button,
   not by opening an HTML file directly from the disk.
3. Tick a box, and look at the game's card in the library: the score is on it.
   When all is well, nothing is said above the guide. There is no line to
   look for.
4. If something is wrong, **Options** above the guide says
   `Your ticks are saved`, followed by one of these:
   - `But this guide shows no Gamerscore`: the guide has not published the
     standard key, or its JSON is malformed. The backend cannot invent it.
   - `But this guide doesn't say how far you are`: the dashboard found no
     score and no checklist it understands.

The server accepts valid score-only snapshots; arrays of up to 10,000 earned
achievements are supported. Larger guides may still sync the overall score by
omitting the array, or split into a smaller number of scored achievements.
The dashboard performs basic validation and does not treat these as official
platform achievements.

Replacing a guide with a newer version of the same one keeps its checkmarks
and its artwork, as long as the storage key and the objective IDs stay the
same. A different guide starts without them. A full dashboard backup before
replacing a guide is still a good idea.
