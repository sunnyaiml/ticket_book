from agent.native_windows import WindowBounds, compute_screen_point, point_in_bounds


def test_compute_screen_point_uses_window_and_dpr_offsets():
    box = {"x": 100, "y": 120, "width": 80, "height": 40}
    metrics = {
        "screenX": 50,
        "screenY": 100,
        "outerWidth": 1200,
        "innerWidth": 1180,
        "outerHeight": 900,
        "innerHeight": 820,
        "devicePixelRatio": 1.0,
    }
    bounds = WindowBounds(50, 100, 1250, 1000, "Chrome", 1)

    x, y = compute_screen_point(box, metrics, bounds)

    assert x == 200
    assert y == 310
    assert point_in_bounds(x, y, bounds)


def test_point_outside_window_is_rejected():
    bounds = WindowBounds(0, 0, 100, 100, "Chrome", 1)
    assert not point_in_bounds(200, 50, bounds)
