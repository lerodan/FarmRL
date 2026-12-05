"""The brain view (spec `brain-view`): colors, layout, values and drawing."""

from pathlib import Path

import numpy as np
import pytest

from farm import replay
from farm.config import AppleConfig, BrainConfig, FarmConfig
from farm.neuro.brain import Architecture, Weights, random_genomes, unflatten
from farm.render.brain_view import (
    GROUPS,
    NEGATIVE,
    NEUTRAL,
    POSITIVE,
    ROW_LABELS,
    brain_layout,
    edge_style,
    node_color,
    output_texts,
)
from farm.sim.critters import random_population
from farm.sim.world import BrainActivity, World

REFERENCE = Path(__file__).resolve().parents[1] / "reference"
PANEL = (0, 0, 760, 1200)
OVERLAY = (1498, 788, 640, 400)


# --- node and connection colors ---


def test_extreme_and_neutral_activations():
    assert node_color(1.0) == POSITIVE == (0x33, 0x8C, 0xED)
    assert node_color(-1.0) == NEGATIVE == (0xEB, 0x62, 0x63)
    assert node_color(0.0) == NEUTRAL == (0x38, 0x38, 0x38)


def test_the_same_activation_always_gives_the_same_color():
    assert node_color(0.37) == node_color(np.float32(0.37)) == node_color(0.37)
    assert node_color(-0.37) != node_color(0.37)


def test_activations_shade_toward_their_pole():
    half = node_color(0.5)
    for channel in range(3):
        low, high = sorted((NEUTRAL[channel], POSITIVE[channel]))
        assert low <= half[channel] <= high
    assert half not in (NEUTRAL, POSITIVE)


def test_strong_and_weak_weights():
    strong, stronger, weak = edge_style(2.0), edge_style(2.5), edge_style(-0.1)
    assert strong == stronger
    (r, g, b, alpha), width = strong
    assert (r, g, b) == POSITIVE and alpha == 230 and width == 4
    (r, g, b, alpha), width = weak
    assert (r, g, b) == NEGATIVE
    assert width == 1
    assert alpha < 50


def test_narrower_lines_in_a_smaller_view():
    assert edge_style(3.0, max_width=2)[1] == 2
    assert edge_style(0.0, max_width=2)[1] == 1


# --- labels and values ---


@pytest.mark.parametrize("rect", [PANEL, OVERLAY])
def test_labels_do_not_overlap(rect):
    import pygame

    pygame.font.init()
    layout = brain_layout(pygame.Rect(rect), 16)
    group_font = pygame.font.Font(None, layout.group_font)
    row_font = pygame.font.Font(None, layout.row_font)
    widest_group = max(group_font.size(label)[0] for label, _, _ in GROUPS)
    widest_row = max(row_font.size(label)[0] for label in ROW_LABELS)
    assert layout.group_label_x + widest_group < layout.row_label_x - widest_row
    assert layout.row_label_x < layout.inputs[0][0] - layout.radius
    widest_value = group_font.size("+1.00 right")[0]  # turn values are in the group font
    assert layout.output_label_x + widest_value < pygame.Rect(rect).right


def test_reading_the_outputs():
    turn, throttle = output_texts(0.5, 0.5)
    assert turn == "+0.50 right"
    assert throttle == "0.75"


def test_turning_left():
    assert output_texts(-0.3, -1.0) == ("-0.30 left", "0.00")


def test_going_straight():
    assert output_texts(-0.001, 1.0) == ("+0.00 straight", "1.00")


# --- layout ---


@pytest.mark.parametrize("rect", [PANEL, OVERLAY])
@pytest.mark.parametrize("hidden", [16, 8])
def test_every_node_inside_the_view(rect, hidden):
    import pygame

    layout = brain_layout(pygame.Rect(rect), hidden)
    assert (len(layout.inputs), len(layout.hidden), len(layout.outputs)) == (16, hidden, 2)
    inside = pygame.Rect(rect)
    for x, y in (*layout.inputs, *layout.hidden, *layout.outputs):
        assert inside.collidepoint(x - layout.radius, y - layout.radius)
        assert inside.collidepoint(x + layout.radius, y + layout.radius)
    assert layout.header.bottom < layout.inputs[0][1] - layout.radius


@pytest.mark.parametrize("rect", [PANEL, OVERLAY])
def test_columns_left_to_right_and_rows_top_to_bottom(rect):
    import pygame

    layout = brain_layout(pygame.Rect(rect), 16)
    assert layout.inputs[0][0] < layout.hidden[0][0] < layout.outputs[0][0]
    for column in (layout.inputs, layout.hidden, layout.outputs):
        ys = [y for _, y in column]
        assert ys == sorted(ys) and len(set(ys)) == len(ys)
    # Sensor groups sit further apart than the rows of one group.
    gaps = np.diff([y for _, y in layout.inputs])
    assert gaps[2] > gaps[0] and gaps[1] == pytest.approx(gaps[0], abs=1)


# --- drawing ---


def one_brain(hidden: int = 16, seed: int = 0) -> Weights:
    arch = Architecture(16, hidden, 2)
    return unflatten(arch, random_genomes(arch, 1, np.random.default_rng(seed)))


def some_activity(hidden: int = 16, seed: int = 0) -> BrainActivity:
    rng = np.random.default_rng(seed)
    return BrainActivity(rng.uniform(-1, 1, 16), rng.uniform(-1, 1, hidden), rng.uniform(-1, 1, 2))


def blank(size=(2150, 1200)):
    import pygame

    surface = pygame.Surface(size)
    surface.fill((120, 160, 90))
    return surface


def pixel(surface, point) -> tuple[int, int, int]:
    return tuple(surface.get_at(point))[:3]


@pytest.fixture
def painter(pygame_display):
    from farm.render.brain_view import BrainPainter

    return BrainPainter()


@pytest.mark.parametrize("hidden, lines", [(16, 256 + 32), (8, 128 + 16)])
def test_one_line_per_weight(painter, hidden, lines):
    drawn = painter.draw(
        blank(), OVERLAY, some_activity(hidden), one_brain(hidden), "bird", 0, False
    )
    assert drawn.lines == lines
    assert len(drawn.nodes) == 16 + hidden + 2


@pytest.mark.parametrize("rect, opacity", [(PANEL, 255), (OVERLAY, 225)])
def test_each_node_shows_its_activation(painter, rect, opacity):
    surface = blank()
    activity = some_activity(seed=3)
    drawn = painter.draw(surface, rect, activity, one_brain(), "rabbit", 4, False, opacity)
    values = [*activity.inputs, *activity.hidden, *activity.outputs]
    for (center, color), value in zip(drawn.nodes, values, strict=True):
        assert color == node_color(value)
        assert pixel(surface, center) == color


def test_the_view_stays_inside_its_rectangle(painter):
    import pygame

    surface = blank()
    before = pygame.surfarray.array3d(surface).copy()
    painter.draw(surface, OVERLAY, some_activity(), one_brain(), "mouse", 0, True, 225)
    after = pygame.surfarray.array3d(surface)
    changed = np.argwhere(np.any(before != after, axis=2))
    x, y, w, h = OVERLAY
    assert changed.size
    assert changed[:, 0].min() >= x and changed[:, 0].max() < x + w
    assert changed[:, 1].min() >= y and changed[:, 1].max() < y + h


def test_the_overlay_background_lets_the_field_show(painter):
    surface = blank()
    painter.draw(surface, OVERLAY, some_activity(), one_brain(), "mouse", 0, False, 225)
    x, y, _, _ = OVERLAY
    corner = pixel(surface, (x + 1, y + 1))
    assert corner != (0x19, 0x19, 0x19)
    assert corner != (120, 160, 90)


def test_an_absent_target(painter):
    config = FarmConfig(apples=AppleConfig(initial_count=0))
    world = World(config, seed=2, genomes=random_population(config, 2))
    assert world.apple_count == 0
    activity = world.brain_activity(5)
    assert np.array_equal(activity.inputs[:3], [0, 0, 0])

    surface = blank()
    weights = Weights(*(w[5:6] for w in world.critters.weights))
    drawn = painter.draw(surface, PANEL, activity, weights, "bird", 5, False)
    for center, color in drawn.nodes[:3]:
        assert color == NEUTRAL
        assert pixel(surface, center) == NEUTRAL


def test_header_of_the_top_elite(painter):
    level = replay.level(replay.open_run(REFERENCE), "best")
    world = level.new_world()
    row = replay.highlight_row(world, level, 0)
    assert level.rank[row] == 0 and level.elite[row]

    weights = Weights(*(w[row : row + 1] for w in world.critters.weights))
    drawn = painter.draw(
        blank(), PANEL, world.brain_activity(row), weights, "bird", 0, bool(level.elite[row])
    )
    assert drawn.header == "bird · rank 1"
    assert drawn.star is not None
    assert drawn.layout.header.colliderect(drawn.star)


def test_no_star_for_a_critter_that_is_not_an_elite(painter):
    drawn = painter.draw(blank(), PANEL, some_activity(), one_brain(), "rabbit", 11, False)
    assert drawn.header == "rabbit · rank 12"
    assert drawn.star is None


def test_lines_are_drawn_again_only_for_another_critter_or_size(painter):
    a, b = one_brain(seed=1), one_brain(seed=2)
    surface = blank()
    for seed in range(3):  # the same critter at three ticks
        painter.draw(surface, OVERLAY, some_activity(seed=seed), a, "bird", 0, True, 225)
    assert painter.layer_builds == 1
    painter.draw(surface, (100, 100, 640, 400), some_activity(), a, "bird", 0, True, 225)
    assert painter.layer_builds == 1  # moved, not resized
    painter.draw(surface, OVERLAY, some_activity(), b, "bird", 1, True, 225)
    assert painter.layer_builds == 2
    painter.draw(surface, PANEL, some_activity(), b, "bird", 1, True)
    assert painter.layer_builds == 3


def test_another_hidden_size_from_the_configuration(painter):
    config = FarmConfig(brain=BrainConfig(hidden=8))
    world = World(config, seed=1, genomes=random_population(config, 1))
    weights = Weights(*(w[0:1] for w in world.critters.weights))
    drawn = painter.draw(blank(), PANEL, world.brain_activity(0), weights, "bird", 0, False)
    assert drawn.lines == 128 + 16
    assert len(drawn.layout.hidden) == 8


# --- corner overlay and side panel ---


@pytest.fixture(scope="module")
def renderer(pygame_display):
    from farm.render.assets import load_assets
    from farm.render.frame import FrameRenderer
    from farm.sim.layout import FarmLayout

    config = FarmConfig()
    return FrameRenderer(
        config, FarmLayout.from_config(config.world, config.foxes.entry), load_assets(config)
    )


@pytest.fixture(scope="module")
def best():
    return replay.level(replay.open_run(REFERENCE), "best")


def frame_pixels(surface) -> np.ndarray:
    import pygame

    return pygame.surfarray.array3d(surface).copy()


def best_overlay(level, world, species: int = 0, brain: bool = True):
    from farm.render.frame import Overlay

    return Overlay(
        label=level.label,
        elite=level.elite,
        highlight=replay.highlight_row(world, level, species),
        brain=brain,
        rank=level.rank,
    )


def test_only_the_corner_changes(renderer, best):
    from farm.app import advance
    from farm.render.frame import brain_overlay_rect

    world = best.new_world()
    advance(world, 300)
    without = frame_pixels(renderer.render(world, best_overlay(best, world, brain=False)))
    assert renderer.brain_drawing is None
    with_view = frame_pixels(renderer.render(world, best_overlay(best, world)))

    rect = brain_overlay_rect((2150, 1200))
    assert (rect.width, rect.height) == (640, 400)
    assert rect.bottomright == (2150 - 12, 1200 - 12)
    inside = np.zeros(without.shape[:2], dtype=bool)
    inside[rect.left : rect.right, rect.top : rect.bottom] = True
    assert np.array_equal(without[~inside], with_view[~inside])
    assert not np.array_equal(without[inside], with_view[inside])
    assert renderer.brain_drawing.header == "bird · rank 1"
    assert renderer.brain_drawing.star is not None


def test_highlight_off(renderer, best):
    from dataclasses import replace

    world = best.new_world()
    off = replace(best_overlay(best, world), highlight=None)
    plain = frame_pixels(renderer.render(world, replace(off, brain=False)))
    assert np.array_equal(frame_pixels(renderer.render(world, off)), plain)
    assert renderer.brain_drawing is None


def test_no_view_when_the_highlighted_species_is_wiped_out(renderer, best):
    from farm.sim.critters import DeathCause

    world = best.new_world()
    c = world.critters
    c.kill(np.flatnonzero(c.species == 0), 1, DeathCause.CAUGHT)
    renderer.render(world, best_overlay(best, world, species=0))
    assert renderer.brain_drawing is None


def test_the_view_follows_the_highlighted_critter_when_it_dies(renderer, best):
    from farm.render.brain_view import node_color
    from farm.sim.critters import DeathCause

    world = best.new_world()
    top = replay.highlight_row(world, best, 0)
    world.critters.kill(np.array([top]), 1, DeathCause.CAUGHT)
    overlay = best_overlay(best, world)
    nxt = overlay.highlight
    assert nxt != top and best.rank[nxt] == 1

    renderer.render(world, overlay)
    drawn = renderer.brain_drawing
    assert drawn.header == "bird · rank 2"
    activity = world.brain_activity(nxt)
    assert [color for _, color in drawn.nodes[:16]] == [node_color(a) for a in activity.inputs]


def test_another_species_by_its_own_rank(renderer, best):
    world = best.new_world()
    renderer.render(world, best_overlay(best, world, species=2))
    assert renderer.brain_drawing.header == "mouse · rank 1"


def test_rank_in_genome_order_without_a_ranking(renderer):
    from farm.render.frame import Overlay

    config = FarmConfig()
    world = World(config, seed=0, genomes=random_population(config, 0))
    renderer.render(world, Overlay(highlight=42, brain=True))
    assert renderer.brain_drawing.header == "rabbit · rank 3"
    assert renderer.brain_drawing.star is None


def test_the_side_panel(renderer, best):
    from farm.render.frame import PANEL_WIDTH

    world = best.new_world()
    panel = renderer.render_panel(world, best_overlay(best, world))
    assert panel.get_size() == (PANEL_WIDTH, 1200) == (760, 1200)
    assert renderer.panel_note is None
    assert renderer.brain_drawing.header == "bird · rank 1"
    assert renderer.brain_drawing.layout.rect.size == (760, 1200)


def test_the_panel_says_when_no_critter_is_highlighted(renderer, best):
    from dataclasses import replace

    world = best.new_world()
    renderer.render_panel(world, replace(best_overlay(best, world), highlight=None))
    assert renderer.panel_note == "no critter highlighted (h)"
    assert renderer.brain_drawing is None


def test_the_panel_says_when_the_view_is_hidden(renderer, best):
    world = best.new_world()
    renderer.render_panel(world, best_overlay(best, world, brain=False))
    assert renderer.panel_note == "brain view hidden (b)"
    assert renderer.brain_drawing is None
