"""The made-up library of the browser demo. None of these games, books, films or shows exist, and neither do the people."""
# type | title | status | genre | creator | year | length | rating | days ago it was finished (or started, for what's still going) | platform or format | more
ROWS = '''
games | Lantern Row | Completed | Adventure | Tin Whistle Studio | 2024 | 14 | 4.5 | 6 | PC | series=Lantern Row; comments=That last bridge. I sat there for a minute.
games | Lantern Row: The Tide | In-Progress | Adventure | Tin Whistle Studio | 2026 | 18 | | 3 | PC | series=Lantern Row; overall_completion=35
games | Paper Comets | Completed | Platform | Ada Lunt | 2023 | 6 | 5 | 34 | Switch | comments=Short, daft, perfect.
games | Iron Orchard | Completed | Strategy | Northlight | 2021 | 48 | 3.5 | 71 | PC | 
games | The Salt Road | Completed | Role-playing | Harbour House | 2025 | 62 | 4 | 120 | PS5 | series=The Salt Road
games | Crooked Mile GP | Completed | Racing | P. Grieve | 2022 | 9 | 3 | 148 | Xbox | 
games | Velvet Protocol | Completed | Stealth | Northlight | 2024 | 11 | 4 | 199 | PC | 
games | Hollow Signal | Completed | Horror | J. Sato | 2025 | 8 | 4.5 | 64 | PC | comments=Played it with the lights on. No shame.
games | Copper Kingdom | Backlog | Strategy | Harbour House | 2023 | 40 | | | PC | 
games | Glass Harbour | Up Next | Adventure | Ada Lunt | 2026 | 12 | | | PS5 | 
games | Winter Engine | On Hold | Simulation | Tin Whistle Studio | 2024 | 30 | | 90 | PC | overall_completion=20
games | Lost Ledger | Backlog | Puzzle | J. Sato | 2020 | 5 | | | Switch | 
games | Amber Tide | Wishlist | Platform | Ada Lunt | 2027 | | | | PC | release_date=+24
games | Quiet Kingdom | Abandoned | Role-playing | P. Grieve | 2019 | 70 | 2 | | PC | 
books | The Glass Lantern | Completed | Fantasy | M. Okafor | 2022 | 412 | 4.5 | 12 | Hardback | quote=Nobody ever got lost on purpose, she said, but it helps.
books | Crooked Street | Completed | Mystery | R. Ashdown | 2018 | 288 | 4 | 41 | Paperback | series=Inspector Vane
books | Crooked River | Completed | Mystery | R. Ashdown | 2020 | 304 | 4 | 58 | Paperback | series=Inspector Vane
books | Salt and Silver | Completed | History | L. Marchetti | 2023 | 366 | 3.5 | 101 | Audiobook | 
books | A Low Winter Sun | Completed | Romance | E. Brandt | 2024 | 254 | 3 | 160 | Kindle | 
books | The Last Protocol | In-Progress | Science fiction | M. Okafor | 2025 | 520 | | 9 | Hardback | progress_percent=46
books | Copper Gardens | Up Next | Fantasy | M. Okafor | 2026 | 480 | | | Hardback | 
books | Iron Street | Backlog | Biography | T. Halloran | 2017 | 340 | | | Paperback | 
books | Crooked Mountain | Wishlist | Mystery | R. Ashdown | 2027 | | | | Hardback | release_date=+47; series=Inspector Vane
movies | Silver Orchard | Completed | Drama | Inez Calloway | 2023 | 2.1 | 4 | 4 | Cinema | 
movies | The Crooked Comet | Completed | Animation | Bo Lindqvist | 2024 | 1.5 | 5 | 15 | Streaming | comments=Cried at a cartoon kettle.
movies | Salt Harbour | Completed | Crime | Inez Calloway | 2019 | 2.2 | 3.5 | 29 | Blu-ray | 
movies | Night Garden | Completed | Horror | W. Achebe | 2022 | 1.7 | 3 | 63 | Streaming | 
movies | Iron Lanterns | Completed | Western | W. Achebe | 2016 | 2.4 | 4.5 | 88 | Blu-ray | 
movies | Two Trains to Tide | Completed | Comedy | Bo Lindqvist | 2021 | 1.6 | 4 | 133 | Cinema | 
movies | Low Empire | Completed | Science fiction | Inez Calloway | 2025 | 2.6 | 4 | 176 | Cinema | 
movies | Paper Engine | Backlog | Documentary | K. Duarte | 2020 | 1.4 | | | Streaming | 
movies | Velvet Mountain | Up Next | Musical | Bo Lindqvist | 2026 | 1.9 | | | Cinema | 
movies | The Crooked Comet Returns | Wishlist | Animation | Bo Lindqvist | 2027 | | | | Cinema | release_date=+11
shows | Harbour Lights | Completed | Drama | Inez Calloway | 2022 | 18 | 4.5 | 20 | Streaming | 
shows | The Ledger | Completed | Crime | K. Duarte | 2023 | 9 | 4 | 77 | Streaming | 
shows | Small Kingdoms | In-Progress | Documentary | K. Duarte | 2025 | 7 | | 8 | TV | progress_percent=60
shows | Hollow Street | In-Progress | Comedy | W. Achebe | 2024 | 12 | | 2 | Streaming | progress_percent=25
shows | Winter Protocol | Up Next | Science fiction | Inez Calloway | 2026 | 10 | | | Streaming | 
shows | Tin Comets | Backlog | Animation | Bo Lindqvist | 2021 | 8 | | | TV | 
'''
LAST_YEAR = '''
games | Silver Engine | Completed | Simulation | Northlight | 2022 | 26 | 4 | 380 | PC | 
games | Low River | Completed | Puzzle | J. Sato | 2023 | 4 | 4.5 | 420 | Switch | 
games | Iron Comets | Completed | Shooter | P. Grieve | 2021 | 10 | 3 | 510 | Xbox | 
books | Amber Street | Completed | Mystery | R. Ashdown | 2016 | 276 | 4 | 395 | Paperback | series=Inspector Vane
books | The Winter Signal | Completed | Science fiction | M. Okafor | 2021 | 498 | 5 | 470 | Hardback | 
movies | Lost Gardens | Completed | Drama | W. Achebe | 2020 | 2.0 | 3.5 | 402 | Streaming | 
movies | Copper Tide | Completed | Crime | Inez Calloway | 2018 | 2.3 | 4 | 560 | Blu-ray | 
shows | Quiet Orchard | Completed | Drama | K. Duarte | 2020 | 24 | 4 | 445 | Streaming | 
'''
SAM = '''
games | Lantern Row | Completed | Adventure | Tin Whistle Studio | 2024 | 16 | 4 | 21 | PC | 
games | Hollow Signal | Completed | Horror | J. Sato | 2025 | 9 | 5 | 40 | PC | 
games | Copper Kingdom | In-Progress | Strategy | Harbour House | 2023 | 40 | | 5 | PC | 
games | Crooked Mile GP | Completed | Racing | P. Grieve | 2022 | 22 | 5 | 9 | Xbox | 
movies | Night Garden | Completed | Horror | W. Achebe | 2022 | 1.7 | 4.5 | 2 | Streaming | 
movies | Low Empire | Completed | Science fiction | Inez Calloway | 2025 | 2.6 | 3 | 170 | Cinema | 
shows | The Ledger | Completed | Crime | K. Duarte | 2023 | 9 | 5 | 30 | Streaming | 
books | Crooked Street | In-Progress | Mystery | R. Ashdown | 2018 | 288 | | 6 | Kindle | 
'''
MAYA = '''
books | The Glass Lantern | Completed | Fantasy | M. Okafor | 2022 | 412 | 5 | 16 | Hardback | 
books | The Winter Signal | Completed | Science fiction | M. Okafor | 2021 | 498 | 4 | 90 | Paperback | 
books | Copper Gardens | In-Progress | Fantasy | M. Okafor | 2026 | 480 | | 4 | Hardback | 
books | Salt and Silver | Completed | History | L. Marchetti | 2023 | 366 | 4.5 | 52 | Hardback | 
games | Paper Comets | Completed | Platform | Ada Lunt | 2023 | 7 | 4.5 | 26 | Switch | 
movies | The Crooked Comet | Completed | Animation | Bo Lindqvist | 2024 | 1.5 | 5 | 14 | Cinema | 
movies | Silver Orchard | Completed | Drama | Inez Calloway | 2023 | 2.1 | 3.5 | 31 | Streaming | 
shows | Harbour Lights | In-Progress | Drama | Inez Calloway | 2022 | 18 | | 1 | Streaming | 
'''


def rows(text, today):
    from datetime import timedelta
    day = lambda n: (today - timedelta(days=n)).isoformat()
    for line in text.strip().splitlines():
        t, title, status, genre, creator, year, length, rating, ago, platform, more = [x.strip() for x in (line + ' ').split('|')]
        a = {'status': status, 'genre': genre, 'creator': creator, 'year': year, 'platform': platform}
        if length: a['length'] = length
        if rating: a['rating'] = rating
        if ago:
            n = int(ago); took = {'games': 9, 'books': 12, 'movies': 0, 'shows': 16}[t]
            if status == 'Completed': a.update(completed_date=day(n), start_date=day(n + took))
            else: a['start_date'] = day(n)
        for x in filter(None, (x.strip() for x in more.split(';'))):
            k, v = x.split('=', 1); a[k] = day(-int(v[1:])) if v.startswith('+') else v
        yield t, title, a
