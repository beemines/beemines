"""Generate a minimalist GitHub profile from public GitHub data; standard library only."""

from __future__ import annotations

from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import html
import json
import math
import os
from pathlib import Path
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
USER = "beemines"
STACK = [
    "Java",
    "Python",
    "Vue",
    "Spring Boot",
    "MySQL",
    "Redis",
    "RocketMQ",
    "Docker",
]


def api(path, body=None):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("A GitHub token is required to refresh public profile data")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "beemines-profile",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    request = urllib.request.Request(
        "https://api.github.com" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers=headers,
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except urllib.error.URLError:
            if attempt == 2:
                raise
        time.sleep(2**attempt)


def esc(value):
    return html.escape(str(value), quote=True)


def svg(width, height, content, label, extra_style=""):
    base_style = (
        "text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}"
        ".mono{font-family:ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img"><title>{esc(label)}</title>'
        f"<style>{base_style}{extra_style}</style>{content}</svg>"
    )


def save(name, content):
    ET.fromstring(content)
    (ASSETS / name).write_text(content, encoding="utf-8")


def text(x, y, value, fill, size=12, weight=400, extra=""):
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" {extra}>{esc(value)}</text>'
    )


def palette(dark):
    if dark:
        return {
            "bg": "#0d1117",
            "surface": "#161b22",
            "border": "#30363d",
            "fg": "#e6edf3",
            "muted": "#8b949e",
            "accent": "#58a6ff",
            "track": "#21262d",
        }
    return {
        "bg": "#ffffff",
        "surface": "#f6f8fa",
        "border": "#d0d7de",
        "fg": "#1f2328",
        "muted": "#656d76",
        "accent": "#0969da",
        "track": "#eaeef2",
    }


def cards(stats, languages, colors, dark):
    pal = palette(dark)
    suffix = "dark" if dark else "light"
    w, h = 380, 162

    # 1. Minimalist 2x2 Stats Card
    frame = (
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8" '
        f'fill="{pal["bg"]}" stroke="{pal["border"]}"/>'
    )
    content = (
        frame
        + text(18, 28, "GitHub activity", pal["fg"], 13, 600)
        + text(w - 18, 28, "Past year", pal["muted"], 11, 400, 'text-anchor="end"')
    )
    tiles = [
        ("Contributions", stats["contributionCalendar"]["totalContributions"]),
        ("Pull requests", stats["totalPullRequestContributions"]),
        ("Commits", stats["totalCommitContributions"]),
        ("Issues", stats["totalIssueContributions"]),
    ]
    tile_w, tile_h = 166, 48
    for i, (label, val) in enumerate(tiles):
        col, row = i % 2, i // 2
        tx = 18 + col * (tile_w + 12)
        ty = 44 + row * (tile_h + 10)
        content += (
            f'<rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="6" '
            f'fill="{pal["surface"]}" stroke="{pal["border"]}" stroke-width="0.8"/>'
        )
        content += text(tx + 12, ty + 18, label, pal["muted"], 10.5, 400)
        content += text(tx + 12, ty + 38, f"{val:,}", pal["fg"], 17, 600, 'class="mono"')

    save(
        f"stats-{suffix}.svg",
        svg(w, h, content, "GitHub contribution statistics for the past year"),
    )

    # 2. Minimalist Donut Ring Chart for Most Used Languages
    content = (
        frame
        + text(18, 28, "Most used languages", pal["fg"], 13, 600)
        + text(w - 18, 28, "Original repos", pal["muted"], 11, 400, 'text-anchor="end"')
    )
    total = sum(languages.values())
    if total:
        ranked = sorted(languages.items(), key=lambda pair: -pair[1])
        shown = ranked[:5] + (
            [("Other", sum(n for _, n in ranked[5:]))] if len(ranked) > 5 else []
        )
        lang_colors = dict(colors, Other="#8b949e")

        # Donut ring geometry
        cx, cy, r = 84, 96, 40
        circumference = 2 * math.pi * r
        gap = 2.0 if len(shown) > 1 else 0.0
        content += (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
            f'stroke="{pal["track"]}" stroke-width="11"/>'
        )
        offset = 0.0
        for name, count in shown:
            frac = count / total
            seg_len = frac * circumference
            draw_len = max(1.5, seg_len - gap)
            content += (
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
                f'stroke="{lang_colors[name]}" stroke-width="11" '
                f'stroke-dasharray="{draw_len:.2f} {circumference:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" '
                f'transform="rotate(-90 {cx} {cy})">'
                f"<title>{esc(name)}: {frac * 100:.1f}%</title></circle>"
            )
            offset += seg_len

        # Center highlight of top language
        top_name, top_count = shown[0]
        top_label = top_name if len(top_name) <= 10 else top_name[:9] + "…"
        content += text(
            cx, cy - 2, top_label, pal["fg"], 12.5, 600, 'text-anchor="middle"'
        )
        content += text(
            cx,
            cy + 14,
            f"{top_count / total * 100:.1f}%",
            pal["muted"],
            11,
            500,
            'text-anchor="middle" class="mono"',
        )

        # Clean right-hand legend
        start_y = 54 if len(shown) >= 6 else 58
        row_step = 17.5 if len(shown) >= 6 else 19.5
        lx = 158
        rx = w - 20
        for i, (name, count) in enumerate(shown):
            y = start_y + i * row_step
            content += (
                f'<circle cx="{lx + 4}" cy="{y - 3.5}" r="3.5" fill="{lang_colors[name]}"/>'
            )
            content += text(lx + 15, y, name, pal["fg"], 11.5, 500)
            content += text(
                rx,
                y,
                f"{count / total * 100:.1f}%",
                pal["muted"],
                11,
                400,
                'text-anchor="end" class="mono"',
            )
    else:
        content += text(18, 86, "No public language data yet", pal["muted"], 12)

    save(
        f"languages-{suffix}.svg",
        svg(
            w,
            h,
            content,
            "Language distribution donut chart by bytes in public original repositories",
        ),
    )


def _simulate_pixel_snake(cols, rows, grid_levels, start_len=4, max_len=16, max_steps=220):
    """Simulate a BFS-hunting snake that genuinely grows when eating green cells."""
    green_cells = [
        (c, r) for c in range(cols) for r in range(rows) if grid_levels[c][r] > 0
    ]
    if not green_cells:
        # Gentle horizontal patrol when no green cells exist yet
        path_states = []
        snake = [(max(0, start_len - 1 - i), 3) for i in range(start_len)]
        path_states.append(list(snake))
        for step in range(1, min(cols, 48)):
            head = ((snake[0][0] + 1) % cols, 3)
            snake = [head] + snake[:-1]
            path_states.append(list(snake))
        return path_states, {}, [0] * start_len

    # Start slightly left of the first green cluster so eating starts right away
    min_c = min(c for c, _ in green_cells)
    start_c = max(start_len - 1, min_c - 3)
    start_r = 3
    snake = [(start_c - i, start_r) for i in range(start_len)]
    target_len = start_len

    grid = [list(col) for col in grid_levels]
    states = [list(snake)]
    eaten_at = {}
    born_step = [0] * start_len
    cur_dir = (1, 0)

    # Check if starting head happens to sit on a green square
    hc, hr = snake[0]
    if grid[hc][hr] > 0:
        lvl = grid[hc][hr]
        grid[hc][hr] = 0
        eaten_at[(hc, hr)] = 0
        target_len = min(max_len, target_len + (2 if lvl >= 3 else 1))

    dirs = [(1, 0), (0, 1), (0, -1), (-1, 0)]

    for step in range(1, max_steps + 1):
        head = snake[0]
        # Exclude tail if it will move out of the way this step
        body_limit = len(snake) - 1 if len(snake) >= target_len else len(snake)
        occupied = set(snake[:body_limit])

        # BFS to nearest remaining green square
        q = deque([(head[0], head[1], None)])
        visited = {head}
        chosen = None

        while q:
            cc, cr, first = q.popleft()
            for dc, dr in dirs:
                nc, nr = cc + dc, cr + dr
                if not (0 <= nc < cols and 0 <= nr < rows):
                    continue
                pos = (nc, nr)
                if pos in visited or pos in occupied:
                    continue
                step_first = first if first is not None else pos
                if grid[nc][nr] > 0:
                    chosen = step_first
                    break
                visited.add(pos)
                q.append((nc, nr, step_first))
            if chosen is not None:
                break

        if chosen is None:
            # All reachable green squares eaten (or temporarily boxed in)
            any_left = any(
                grid[c][r] > 0 for c in range(cols) for r in range(rows)
            )
            if not any_left:
                # Glide 4 clean steps out after finishing
                for _ in range(4):
                    hc2, hr2 = snake[0]
                    occ2 = set(snake[:-1])
                    moved = None
                    for dc, dr in [cur_dir] + dirs:
                        nc, nr = hc2 + dc, hr2 + dr
                        if 0 <= nc < cols and 0 <= nr < rows and (nc, nr) not in occ2:
                            moved = (nc, nr)
                            cur_dir = (dc, dr)
                            break
                    if not moved:
                        break
                    snake = [moved] + snake[:-1]
                    states.append(list(snake))
                break
            # Fallback safe neighbor to unbox
            for dc, dr in [cur_dir] + dirs:
                nc, nr = head[0] + dc, head[1] + dr
                if 0 <= nc < cols and 0 <= nr < rows and (nc, nr) not in occupied:
                    chosen = (nc, nr)
                    break
            if chosen is None:
                break

        cur_dir = (chosen[0] - head[0], chosen[1] - head[1])
        snake = [chosen] + snake

        if grid[chosen[0]][chosen[1]] > 0:
            lvl = grid[chosen[0]][chosen[1]]
            grid[chosen[0]][chosen[1]] = 0
            eaten_at[chosen] = step
            if target_len < max_len:
                target_len = min(max_len, target_len + (2 if lvl >= 3 else 1))

        while len(snake) > target_len:
            snake.pop()

        while len(born_step) < len(snake):
            born_step.append(step)

        states.append(list(snake))

    return states, eaten_at, born_step


def snake_calendar(calendar, dark):
    """Render a frameless minimalist pixel snake eating real GitHub contribution cells."""
    pal = palette(dark)
    weeks = calendar["weeks"]
    cols = len(weeks)
    rows = 7
    cell, gap = 10, 3
    step_px = cell + gap
    left, top = 12, 22
    width = cols * step_px - gap + left * 2
    height = top + rows * step_px - gap + 28

    levels = (
        ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
        if dark
        else ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
    )
    eaten_fill = "#11161d" if dark else "#f4f6f8"
    level_index = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }

    grid_levels = [[0] * rows for _ in range(cols)]
    grid_meta = [[None] * rows for _ in range(cols)]
    month_labels = []
    seen_months = set()

    for col, week in enumerate(weeks):
        for day in week["contributionDays"]:
            wd = day["weekday"]
            lvl = level_index.get(day["contributionLevel"], 0)
            if day["contributionCount"] > 0 and lvl == 0:
                lvl = 1
            grid_levels[col][wd] = lvl
            grid_meta[col][wd] = (day["date"], day["contributionCount"])
            dt = datetime.strptime(day["date"], "%Y-%m-%d")
            ym = (dt.year, dt.month)
            if ym not in seen_months:
                if col < cols - 2:
                    month_labels.append((left + col * step_px, dt.strftime("%b")))
                seen_months.add(ym)

    states, eaten_at, born_step = _simulate_pixel_snake(cols, rows, grid_levels)
    total_steps = max(1, len(states) - 1)
    dur = max(12.0, min(32.0, total_steps * 0.145))

    def cell_xy(c, r):
        return left + c * step_px, top + r * step_px

    css_rules = [
        "@media(prefers-reduced-motion:reduce){.snk-anim{display:none}.snk-cell{animation:none!important}}",
        ".snk-seg{will-change:transform,opacity}",
    ]

    # 1. Month labels
    content = ""
    for mx, mlabel in month_labels:
        content += text(mx, 13, mlabel, pal["muted"], 10, 400)

    # 2. Contribution grid cells (eaten cells fade smoothly when the snake reaches them)
    for c in range(cols):
        for r in range(rows):
            meta = grid_meta[c][r]
            if meta is None:
                continue
            date_str, count = meta
            lvl = grid_levels[c][r]
            x, y = cell_xy(c, r)
            fill = levels[lvl]
            cls = ""
            if (c, r) in eaten_at:
                es = eaten_at[(c, r)]
                p0 = max(0.0, (es - 0.15) / total_steps * 100.0)
                p1 = min(98.0, (es + 0.35) / total_steps * 100.0)
                anim_name = f"c{c}_{r}"
                css_rules.append(
                    f"@keyframes {anim_name}{{"
                    f"0%,{p0:.2f}%{{fill:{fill}}}"
                    f"{p1:.2f}%,98.2%{{fill:{eaten_fill}}}"
                    f"100%{{fill:{fill}}}}}"
                )
                css_rules.append(
                    f".{anim_name}{{animation:{anim_name} {dur:.2f}s linear infinite}}"
                )
                cls = f' class="snk-cell {anim_name}"'
            content += (
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
                f'fill="{fill}"{cls}><title>{date_str}: {count} contributions</title></rect>'
            )

    # 3. Minimalist Pixel Snake segments (grow dynamically via CSS keyframes)
    max_reached = len(born_step)
    head_color = "#39d353" if dark else "#2da44e"
    body_even = "#58a6ff" if dark else "#0969da"
    body_odd = "#79c0ff" if dark else "#218bff"
    eye_color = "#0d1117" if dark else "#ffffff"

    snake_svg = '<g class="snk-anim" shape-rendering="crispEdges">'

    # Draw tail-to-head so head stays cleanly on top
    for seg_idx in range(max_reached - 1, -1, -1):
        b_step = born_step[seg_idx]
        frames = []

        # Collect coordinate for each step (clamp to birth/last valid pos before born)
        def seg_pos_at(s_idx):
            st = states[s_idx]
            if seg_idx < len(st):
                return st[seg_idx]
            return st[-1]

        if b_step > 0:
            # Stay hidden until exact growth step
            bx, by = cell_xy(*seg_pos_at(b_step))
            p_before = max(0.0, (b_step - 0.05) / total_steps * 100.0)
            p_born = b_step / total_steps * 100.0
            frames.append(f"0%,{p_before:.2f}%{{transform:translate({bx}px,{by}px);opacity:0}}")
            frames.append(f"{p_born:.2f}%{{transform:translate({bx}px,{by}px);opacity:1}}")

        last_xy = None
        for s_idx in range(b_step, len(states)):
            xy = cell_xy(*seg_pos_at(s_idx))
            pct = s_idx / total_steps * 100.0
            if xy != last_xy or s_idx == len(states) - 1:
                if s_idx == 0:
                    frames.append(f"0%{{transform:translate({xy[0]}px,{xy[1]}px);opacity:1}}")
                elif b_step == 0 or s_idx > b_step:
                    if s_idx == len(states) - 1:
                        frames.append(f"100%{{transform:translate({xy[0]}px,{xy[1]}px);opacity:1}}")
                    else:
                        frames.append(f"{pct:.2f}%{{transform:translate({xy[0]}px,{xy[1]}px)}}")
                last_xy = xy

        anim_name = f"s{seg_idx}"
        css_rules.append(f"@keyframes {anim_name}{{{''.join(frames)}}}")
        css_rules.append(
            f".{anim_name}{{animation:{anim_name} {dur:.2f}s linear infinite}}"
        )

        if seg_idx == 0:
            # Crisp symmetric pixel head (clean in all 4 directions) + subtle blinking eyes
            css_rules.append(
                "@keyframes snk-blink{0%,92%,100%{opacity:1}95%,97%{opacity:0.2}}"
                ".snk-e{animation:snk-blink 4.2s steps(1) infinite}"
            )
            snake_svg += (
                f'<g class="snk-seg {anim_name}">'
                f'<rect x="0" y="0" width="10" height="10" fill="{head_color}"/>'
                f'<rect class="snk-e" x="2" y="3" width="2" height="2" fill="{eye_color}"/>'
                f'<rect class="snk-e" x="6" y="3" width="2" height="2" fill="{eye_color}"/>'
                f"</g>"
            )
        else:
            ratio = 1.0 - seg_idx / (max_reached + 1.5)
            sz = max(6, int(round(6 + ratio * 4)))
            pad = (cell - sz) / 2.0
            op = max(0.42, min(0.95, 0.42 + ratio * 0.53))
            col_fill = body_even if seg_idx % 2 == 0 else body_odd
            snake_svg += (
                f'<g class="snk-seg {anim_name}">'
                f'<rect x="{pad:.1f}" y="{pad:.1f}" width="{sz}" height="{sz}" '
                f'fill="{col_fill}" fill-opacity="{op:.2f}"/>'
                f"</g>"
            )

    snake_svg += "</g>"
    content += snake_svg

    # 4. Minimalist footer
    footer_y = height - 8
    content += text(
        left,
        footer_y,
        f"{calendar['totalContributions']} contributions · Past year",
        pal["muted"],
        10,
        400,
    )
    content += text(width - 108, footer_y, "Less", pal["muted"], 9.5, 400)
    for i, c_fill in enumerate(levels):
        content += (
            f'<rect x="{width - 84 + i * 11}" y="{footer_y - 8}" '
            f'width="8" height="8" rx="1.5" fill="{c_fill}"/>'
        )
    content += text(width - 25, footer_y, "More", pal["muted"], 9.5, 400)

    save(
        f"snake-{'dark' if dark else 'light'}.svg",
        svg(
            width,
            height,
            content,
            "Minimalist pixel snake eating real GitHub contribution cells",
            extra_style="".join(css_rules),
        ),
    )


def readme(merged):
    stack_line = " · ".join(f"`{item}`" for item in STACK)
    lines = [
        "### Hi, I'm beemines",
        "",
        "CS student building **full-stack systems** and **AI agent tooling**.  ",
        stack_line,
        "",
        "<p>",
    ]
    for name, label in [
        ("stats", "GitHub activity statistics"),
        ("languages", "Most used languages donut chart"),
    ]:
        lines += [
            "  <picture>",
            f'    <source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg" />',
            f'    <img src="./assets/{name}-light.svg" width="48.5%" alt="{label}" />',
            "  </picture>",
        ]
    lines += [
        "</p>",
        "",
        "<picture>",
        '  <source media="(prefers-color-scheme: dark)" srcset="./assets/snake-dark.svg" />',
        '  <img src="./assets/snake-light.svg" width="100%" alt="Minimalist pixel snake eating my GitHub contribution grid" />',
        "</picture>",
        "",
        "#### Selected contributions",
        "",
    ]
    if merged:
        lines += [
            "| Pull Request | Summary | Status |",
            "| --- | --- | --- |",
        ]
        for item in merged[:6]:
            name = item["repo"].split("/")[-1]
            summary = item["summary"].replace("|", "\\|")
            lines.append(
                f"| [**{name} #{item['number']}**]({item['url']}) | {summary} | Merged |"
            )
    else:
        lines.append("Selected merged contributions will appear here.")

    lines += [
        "",
        "<sub>Profile data refreshes every six hours. The table includes selected, merged pull requests.</sub>",
        "",
    ]
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    query = """query($login:String!,$after:String){user(login:$login){contributionsCollection{totalCommitContributions totalIssueContributions totalPullRequestContributions contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}} repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){pageInfo{hasNextPage endCursor}nodes{name languages(first:100,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""
    stats = None
    languages = defaultdict(int)
    colors = {}
    after = None
    while True:
        result = api(
            "/graphql", {"query": query, "variables": {"login": USER, "after": after}}
        )
        if result.get("errors"):
            raise RuntimeError("GitHub GraphQL failed: " + json.dumps(result["errors"]))
        user = result["data"]["user"]
        stats = user["contributionsCollection"]
        for repo in user["repositories"]["nodes"]:
            if repo["name"] == USER:
                continue
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"]
                languages[name] += edge["size"]
                colors[name] = edge["node"]["color"] or "#8b949e"
        info = user["repositories"]["pageInfo"]
        if not info["hasNextPage"]:
            break
        after = info["endCursor"]
    candidates = json.loads(
        (ROOT / "selected-contributions.json").read_text(encoding="utf-8")
    )

    def check(item):
        pr = api(f"/repos/{item['repo']}/pulls/{item['number']}")
        if pr["user"]["login"].lower() != USER or not pr["merged"]:
            return None
        return dict(item, url=pr["html_url"], merged_at=pr["merged_at"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        merged = [item for item in pool.map(check, candidates) if item]
    merged.sort(key=lambda item: item["merged_at"], reverse=True)
    ASSETS.mkdir(exist_ok=True)
    for dark in [False, True]:
        cards(stats, languages, colors, dark)
        snake_calendar(stats["contributionCalendar"], dark)
    readme(merged)
    print(
        f"Generated profile: {stats['contributionCalendar']['totalContributions']} contributions; {len(merged)} selected merged PRs"
    )


if __name__ == "__main__":
    main()
