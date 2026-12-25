import numpy as np
import pytest
from hazardcolor import color as c, metrics as m, optimize as o, palettes as p


def test_ciede2000_sharma_reference():
    # Sharma, Wu & Dalal (2005) の検証用データから抜粋
    rows = [((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
            ((50, 0, 0), (50, -1, 2), 2.3669),
            ((50, 2.5, 0), (73, 25, -18), 27.1492),
            ((50, 2.5, 0), (50, 3.2592, 0.3350), 1.0000),
            ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
            ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082)]
    for a, b, want in rows:
        assert c.ciede2000(a, b) == pytest.approx(want, abs=1e-4)


def test_white_is_preserved():
    w = np.array([[255., 255, 255]])
    for v in m.VISIONS:
        assert np.allclose(c.lab(w, v), [100, 0, 0], atol=0.02)
    for v in ("protan", "deutan"):
        assert np.allclose(c.simulate(w, v, "vienot"), 1, atol=1e-6)


def test_vienot_matches_published_form():
    # 1型・2型では R'=G' になる (同論文の行列の性質)
    for M in c.VIENOT.values():
        assert np.allclose(M[0], M[1], atol=2e-3)
    assert np.allclose(c.VIENOT["protan"][0], [.11238, .88762, 0], atol=2e-3)
    assert np.allclose(c.VIENOT["deutan"][0], [.29275, .70725, 0], atol=2e-3)


def test_fourth_value_is_transparency():
    # 表3-2: RGBα を「透過率」として白地に重ねるとRGB列に一致する
    got = c.composite(p.DETAILED_RGBT[:, :3], p.DETAILED_RGBT[:, 3], [255, 255, 255])
    assert np.abs(got - p.DETAILED).max() <= 2.5
    # 「不透明度」と解釈すると一致しない
    bad = c.composite(p.DETAILED_RGBT[:, :3], 255 - p.DETAILED_RGBT[:, 3], [255, 255, 255])
    assert np.abs(bad - p.DETAILED).max() > 50


def test_observer_limits():
    assert np.allclose(m.read_legend(p.STANDARD, "normal", 1e-6, 100, 0), np.eye(6))
    P = m.read_legend(p.STANDARD, "normal", 5, 1000, 0)
    assert np.allclose(P.sum(1), 1)


def test_standard_shift_is_zero():
    assert o.shift_from_standard(p.STANDARD) == pytest.approx(0)
