"""The deck (spec `presentation-deck`): its slides and notes, the numbers on them, the code on
them, that it loads nothing from outside `presentation/`, and that its farm frame is current."""

import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "presentation"
INDEX = DECK / "index.html"
DECK_CSS = DECK / "deck.css"
DECK_JS = DECK / "deck.js"
VENDOR = DECK / "vendor"
REFERENCE = ROOT / "reference"
VIDEOS = "assets/videos/"
FARM = Path(sys.executable).parent / "farm"
FARM_FRAME = ("snapshot", "--run", "reference", "--best", "--ticks", "600")
"""The `farm` command that draws `assets/farm.png`, the frame of slide 3."""


class _Links(HTMLParser):
    """Every `src` and `href` of a page, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.links += [value for name, value in attrs if name in ("src", "href") and value]


def page_links(html: str) -> list[str]:
    parser = _Links()
    parser.feed(html)
    return parser.links


def css_urls(css: str) -> list[str]:
    """The targets of every `url(…)` in a style sheet, quoted or not."""
    return [m.group(2) for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", css)]


REMOTE = re.compile(r"https?:|[\"'(=]\s*//")
"""A web address: `http:`, `https:`, or one starting with `//` inside quotes, `url(` or after
`=`. A `//` comment in a script is not one."""


def remote_references(text: str) -> list[str]:
    """Each remote reference in `text`, with the 30 characters around it."""
    return [text[max(m.start() - 30, 0) : m.end() + 30] for m in REMOTE.finditer(text)]


def video_names() -> set[str]:
    """The files `farm record --run reference --milestones --grid` writes."""
    from farm.cli import DEFAULT_MILESTONES
    from farm.evaluation import resolve_generations
    from farm.record import GRID_FILE, milestone_file
    from farm.runs import load_run

    milestones = resolve_generations(load_run(REFERENCE), DEFAULT_MILESTONES.split(","))
    return {milestone_file(g) for g in milestones} | {GRID_FILE}


def link_problems(deck: Path) -> list[str]:
    """Each `src` and `href` of the deck's page, and each `url(…)` of its style sheet, that
    does not name a file inside the deck. Videos are git-ignored, so they need only be under
    `assets/videos/` and named as `farm record` names them."""
    links = page_links((deck / "index.html").read_text())
    links += css_urls((deck / "deck.css").read_text())
    names = video_names()
    problems = []
    for link in links:
        if link.startswith(("#", "data:")):
            continue
        target = (deck / link).resolve()
        if not target.is_relative_to(deck.resolve()):
            problems.append(f"{link}: outside presentation/")
        elif link.startswith(VIDEOS):
            if link.removeprefix(VIDEOS) not in names:
                problems.append(f"{link}: not a video farm record writes ({sorted(names)})")
        elif not target.is_file():
            problems.append(f"{link}: no such file")
    return problems


def test_every_link_names_a_file_of_the_deck():
    assert link_problems(DECK) == []


def test_the_deck_shows_videos_farm_record_writes():
    videos = [link for link in page_links(INDEX.read_text()) if link.endswith(".mp4")]
    assert videos
    assert all(link.startswith(VIDEOS) for link in videos)


def test_nothing_comes_from_the_network():
    for file in (INDEX, DECK_CSS, DECK_JS):
        assert remote_references(file.read_text()) == [], file.name


def test_the_vendored_styles_load_nothing_remote():
    sheets = sorted(VENDOR.rglob("*.css"))
    assert DECK / "vendor/reveal.js/theme/black.css" in sheets
    for sheet in sheets:
        css = sheet.read_text()
        remote = [url for url in css_urls(css) if not url.startswith("data:")]
        assert remote == [], sheet.name
        assert "@import" not in css, sheet.name


# --- the checks catch what they are for ---


def test_a_cdn_script_is_caught():
    html = '<script src="https://cdn.jsdelivr.net/npm/reveal.js/dist/reveal.js"></script>'
    assert remote_references(html)
    assert remote_references('<script src="//cdn.example.org/x.js"></script>')
    assert remote_references("@font-face { src: url(//fonts.example.org/a.woff2); }")
    assert not remote_references("  // a comment in a script\n")


def test_a_missing_image_is_caught(tmp_path):
    deck = tmp_path / "presentation"
    deck.mkdir()
    page = INDEX.read_text().replace("</body>", '<img src="assets/nowhere.png"></body>')
    (deck / "index.html").write_text(page)
    for link in page_links(page):
        if not link.startswith(VIDEOS) and (DECK / link).is_file():
            (deck / link).parent.mkdir(parents=True, exist_ok=True)
            (deck / link).write_bytes(b"")
    (deck / "deck.css").write_text("body { background: url(assets/nowhere.svg); }")
    assert link_problems(deck) == [
        "assets/nowhere.png: no such file",
        "assets/nowhere.svg: no such file",
    ]


def test_a_link_outside_the_deck_is_caught(tmp_path):
    deck = tmp_path / "presentation"
    deck.mkdir()
    (deck / "index.html").write_text('<img src="../reference/best.npz">')
    (deck / "deck.css").write_text("")
    assert link_problems(deck) == ["../reference/best.npz: outside presentation/"]


def test_an_unknown_video_is_caught(tmp_path):
    deck = tmp_path / "presentation"
    deck.mkdir()
    (deck / "index.html").write_text('<video src="assets/videos/gen_0300.mp4"></video>')
    (deck / "deck.css").write_text("")
    [problem] = link_problems(deck)
    assert problem.startswith("assets/videos/gen_0300.mp4: not a video farm record writes")


# --- the farm frame ---


def snapshot(*args: str, out: Path) -> bytes:
    env = {k: v for k, v in os.environ.items() if k != "SDL_VIDEODRIVER"}
    result = subprocess.run(
        [FARM, *args, "--out", str(out)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    return out.read_bytes()


def test_the_farm_frame_is_current(tmp_path):
    """`assets/farm.png` is what `farm snapshot --run reference --best --ticks 600` draws; if
    this fails after a change to the farm's art or simulation, draw it again and commit."""
    fresh = snapshot(*FARM_FRAME, out=tmp_path / "farm.png")
    assert (DECK / "assets" / "farm.png").read_bytes() == fresh


# --- reading the slides ---

TITLES = (
    "Critters that learn to survive",
    "Learning by evolution",
    "The farm",
    "No instructions",
    "How a neural network works",
    "Activation functions",
    "The brain",
    "The genome",
    "The generation loop",
    "Crossover and mutation",
    "Evolution in video",
    "Fitness over the generations",
    "What each species learned",
    "Limits and next steps",
)
"""The slides' titles, in order (design §5)."""

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
EXEMPT = {"pre", "code", "sub", "script", "style"}
"""Elements whose digits are not checked: code, and the subscripts of the equations' notation."""
HIDDEN = " \u2026 "
"""What a checked-elsewhere element (code, a marked number) reads as in a slide's text."""


class Slide:
    def __init__(self) -> None:
        self.title = ""
        self.notes = ""
        self.text = ""
        """Everything shown or said on the slide, its notes included, with the code and the
        marked numbers replaced by `HIDDEN`."""


class Deck(HTMLParser):
    """The slides of `index.html`: the top-level `section`s of `div.slides`, with their
    titles, notes and text, the marked numbers (`data-fact`) and the code snippets
    (`code[data-source]`)."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.slides: list[Slide] = []
        self.facts: list[tuple[int, str, str]] = []
        """(slide number, fact key, text) of each marked number."""
        self.snippets: list[tuple[int, str, str]] = []
        """(slide number, source file, code) of each code snippet."""
        self._stack: list[tuple[str, dict]] = []
        self._capture: list[list] = []
        self.feed(html)
        self.close()

    def _inside(self, test) -> bool:
        return any(test(tag, attrs) for tag, attrs in self._stack)

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or "" for k, v in attrs}
        parent = self._stack[-1] if self._stack else None
        if tag == "section" and parent and "slides" in parent[1].get("class", "").split():
            self.slides.append(Slide())
        hidden = self._hidden()
        if tag in VOID:
            return
        self._stack.append((tag, attrs))
        if "data-fact" in attrs or (tag == "code" and "data-source" in attrs):
            self._capture.append([tag, attrs, len(self._stack), ""])
        if self.slides and not hidden and self._hidden():
            self.slides[-1].text += HIDDEN

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        while self._stack:
            depth = len(self._stack)
            open_tag, _ = self._stack.pop()
            if self._capture and self._capture[-1][2] == depth:
                name, attrs, _, text = self._capture.pop()
                number = len(self.slides)
                if "data-fact" in attrs:
                    self.facts.append((number, attrs["data-fact"], text))
                else:
                    self.snippets.append((number, attrs["data-source"], text))
            if open_tag == tag:
                break

    def handle_data(self, data):
        for capture in self._capture:
            capture[3] += data
        if not self.slides or not self._inside(lambda t, a: t == "section"):
            return
        slide = self.slides[-1]
        if self._inside(lambda t, a: t in ("h1", "h2")) and not self._inside(
            lambda t, a: t == "aside"
        ):
            slide.title += data
        if self._inside(lambda t, a: t == "aside" and "notes" in a.get("class", "").split()):
            slide.notes += data
        if not self._hidden():
            slide.text += data

    def _hidden(self) -> bool:
        return self._inside(lambda t, a: t in EXEMPT or "data-fact" in a)


def deck() -> Deck:
    return Deck(INDEX.read_text())


def squeeze(text: str) -> str:
    return " ".join(text.split())


def test_the_slides_in_order():
    slides = deck().slides
    assert [squeeze(s.title) for s in slides] == list(TITLES)
    for number, slide in enumerate(slides, 1):
        assert squeeze(slide.notes), f"slide {number} has no speaker note"


# --- the numbers ---


def num(value: float) -> str:
    return f"{value:g}"


def reference_facts() -> dict[str, str]:
    """Every number the deck may state, by fact key, as the slides write it, from the
    reference run and its configuration."""
    from farm import diagrams
    from farm.cli import DEFAULT_MILESTONES
    from farm.evaluation import improvements, read_csv, resolve_generations
    from farm.runs import load_run
    from farm.sim.critters import architecture

    run = load_run(REFERENCE)
    config = run.config
    arch = architecture(config)
    tps = config.world.ticks_per_second
    species = config.critters.species
    facts = {
        "generations": num(run.generations),
        "gen.last": num(run.best().generation),
        "per_species": num(config.critters.per_species),
        "critters": num(config.critters.per_species * len(species)),
        "tps": num(tps),
        "apples.initial": num(config.apples.initial_count),
        "apples.max": num(config.apples.max_count),
        "fox.count": num(config.foxes.count),
        "fox.speed": num(config.foxes.speed),
        "fox.grace": num(config.foxes.grace_s),
        "fox.rest": num(config.foxes.rest_s),
        "fox.every": num(config.foxes.new_fox_every_s),
        "round.cap": num(config.round.max_ticks / tps),
        "round.end_alive": num(config.round.end_alive),
        "inputs": num(arch.inputs),
        "hidden": num(arch.hidden),
        "outputs": num(arch.outputs),
        "genome_size": num(arch.genome_size),
        "block.w1": num(arch.inputs * arch.hidden),
        "block.b1": num(arch.hidden),
        "block.w2": num(arch.hidden * arch.outputs),
        "block.b2": num(arch.outputs),
        "init_std": num(config.brain.init_std),
        "elites": num(config.evolution.elites),
        "children": num(config.critters.per_species - config.evolution.elites),
        "parents": num(config.evolution.parents),
        "mutation.rate": num(config.evolution.mutation_rate),
        "mutation.std": num(config.evolution.mutation_std),
    }
    for s in species:
        facts[f"speed.{s.name}"] = num(s.speed)
        facts[f"energy.{s.name}"] = num(s.energy_per_apple_s)
        facts[f"reserve.{s.name}"] = num(s.max_energy_s)
    milestones = resolve_generations(run, DEFAULT_MILESTONES.split(","))
    for n, generation in enumerate(milestones, 1):
        facts[f"milestone.{n}"] = num(generation)
    breeding = diagrams.breed(diagrams.load_genomes(run))
    window = slice(0, diagrams.WINDOW)
    facts["diagram.window"] = num(diagrams.WINDOW)
    facts["diagram.mutations"] = num(int((breeding.mutant[window] != breeding.child[window]).sum()))
    rows = read_csv(REFERENCE / "eval.csv")
    found = improvements(rows)
    facts["eval.seeds"] = num(rows[0].seeds)
    facts["eval.first"] = num(found[0].first)
    facts["eval.last"] = num(found[0].last)
    for row in rows:
        when = "first" if row.generation == found[0].first else "last"
        facts[f"life.{when}.{row.species}"] = f"{row.mean_life_ticks / tps:.1f}"
    for i in found:
        facts[f"factor.{i.species}"] = f"\u00d7{i.ratio:.2f}"
    return facts


FACTS = reference_facts()


def fact_problems(d: Deck) -> list[str]:
    """Each marked number that does not state its fact, and each digit left unmarked, with
    the text around it."""
    problems = []
    for number, key, text in d.facts:
        if key not in FACTS:
            problems.append(f"slide {number}: unknown fact {key!r} ({text!r})")
        elif text != FACTS[key]:
            problems.append(
                f"slide {number}: {key} reads {text!r}, the reference run says {FACTS[key]!r}"
            )
    for number, slide in enumerate(d.slides, 1):
        text = squeeze(slide.text)
        for m in re.finditer(r"\d+", text):
            context = text[max(m.start() - 30, 0) : m.end() + 30]
            problems.append(f"slide {number}: unmarked number {m.group()!r} in {context!r}")
    return problems


def test_the_reference_facts():
    assert FACTS["genome_size"] == "306"
    assert FACTS["gen.last"] == "299" and FACTS["generations"] == "300"
    assert FACTS["speed.bird"] == "8" and FACTS["speed.rabbit"] == "6.75"
    assert FACTS["factor.bird"] == "\u00d73.90"
    assert FACTS["factor.rabbit"] == "\u00d73.40"
    assert FACTS["factor.mouse"] == "\u00d73.57"
    assert FACTS["life.last.mouse"] == "101.7"
    assert [FACTS[f"milestone.{n}"] for n in (1, 2, 3, 4)] == ["0", "10", "50", "299"]


def test_every_number_states_its_fact():
    assert fact_problems(deck()) == []


# --- the code ---


def found_at(run: list[str], file_lines: list[str], start: int) -> int | None:
    """Where `run` first appears in `file_lines`, from `start` on, line for line. The whole
    run may be shown dedented: every line then lacks the same leading spaces."""
    for i in range(start, len(file_lines) - len(run) + 1):
        indent = file_lines[i][: len(file_lines[i]) - len(run[0])]
        if indent.strip():
            continue
        if all(file_lines[i + k] == (indent + line if line else "") for k, line in enumerate(run)):
            return i
    return None


def snippet_problems(d: Deck) -> list[str]:
    """Each code snippet whose lines are not in its source file. A line that is exactly
    `...` stands for omitted lines: each run of lines between them must appear in the file
    one after another, and the runs in the order shown. A run may be dedented as a whole."""
    problems = []
    for number, source, code in d.snippets:
        lines = [line.rstrip() for line in code.strip("\n").splitlines()]
        runs: list[list[str]] = [[]]
        for line in lines:
            if line.strip() == "...":
                runs.append([])
            else:
                runs[-1].append(line)
        path = ROOT / source
        if not path.is_file():
            problems.append(f"slide {number}: {source} does not exist")
            continue
        file_lines = [line.rstrip() for line in path.read_text().splitlines()]
        start = 0
        for run in (r for r in runs if r):
            at = found_at(run, file_lines, start)
            if at is None:
                problems.append(
                    f"slide {number}: the snippet from {source} starting {run[0].strip()!r} "
                    "is not in the file as shown"
                )
                break
            start = at + len(run)
    return problems


def test_the_code_is_the_repository_code():
    assert snippet_problems(deck()) == []
