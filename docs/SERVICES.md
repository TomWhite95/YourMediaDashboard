# A service of your own

A library you made can look things up on a website, if that website has an address for programs (an API) that answers in JSON. You describe it in one small file. No code.

Add the file under **Settings → Connections → Where details and artwork come from → Add a service**. You're shown which address it uses before anything happens.

Start from the one for LEGO: [rebrickable.json](../dashboard/services/rebrickable.json).

| | What goes in it |
|---|---|
| `id`, `name`, `about` | A short name without spaces, its real name, and one line about it |
| `site`, `hint` | Its home page, and what to type in the search box |
| `address` | Where it answers. Everything below comes after it |
| `pause` | Seconds between two questions. Never less than 1. Look up how often you may ask |
| `pictures` | The hosts its pictures come from, five at most |
| `key` | Only when people need one. `page` is where they get it, `how` says it in words, `header` and `value` say how it's sent, with `{key}` in it |
| `search` | `path`, `ask` (what goes after the `?`, with `{q}` for what was typed) and `rows` (where the results are in the answer) |
| `number` | For things that go by a number: `digits` (fewest and most), `first`, and `path` with `{number}` in it |
| `lists` | Names that only come as a number, such as themes. Fetched once, and kept for `days` |
| `row` | How to read one result: `id`, `title`, `about` (parts of one line), `cover`, `thumb`, `first`, and `into` (which box gets which value) |
| `extra` | Boxes that aren't one of the usual ones, and what such a box is called in a library |
| `same` | The box that tells whether you have this one already |

A value is a name in the answer (`"year"`, `"image.small"`), words with names in them (`"{num_parts} pieces"`), `{"from": name, "most": 2}` for the first few of a list, or `{"list": "themes", "id": name}` for something from one of the lists.

## What a file can't do

- Take the place of a service that comes with the dashboard.
- Go anywhere but its own address, or to anything on your home network.
- See your library, your other keys, or anything else on your PC. It only gets what you type in the search box.

**Before you share one,** check that the website allows this kind of use, and say who made the data.
