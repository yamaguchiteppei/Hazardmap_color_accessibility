"""色変換・色覚シミュレーション・色差 (すべて numpy、末尾の軸が3成分)。"""
import numpy as np

M_RGB2XYZ = np.array([
    [0.4123907993, 0.3575843394, 0.1804807884],
    [0.2126390059, 0.7151686788, 0.0721923154],
    [0.0193308187, 0.1191947798, 0.9505321522],
])
WHITE = M_RGB2XYZ.sum(axis=1)  # D65 (Y=1)

# Machado, Oliveira & Fernandes (2009), severity 1.0。線形RGBに適用する。
MACHADO = {
    "protan": np.array([[0.152286, 1.052583, -0.204868],
                        [0.114503, 0.786281, 0.099216],
                        [-0.003882, -0.048116, 1.051998]]),
    "deutan": np.array([[0.367322, 0.860646, -0.227968],
                        [0.280085, 0.672501, 0.047413],
                        [-0.011820, 0.042940, 0.968881]]),
    "tritan": np.array([[1.255528, -0.076749, -0.178779],
                        [-0.078411, 0.930809, 0.147602],
                        [0.004733, 0.691367, 0.303900]]),
}


def _vienot():
    """Viénot, Brettel & Mollon (1999) の射影を定義から導く (1型・2型のみ)。

    白と青を不変に保つ平面へ、欠けた錐体の軸に沿って射影する。
    """
    xyz2lms = np.array([[0.15514, 0.54312, -0.03286],
                        [-0.15514, 0.45684, 0.03286],
                        [0.0, 0.0, 0.00801]])
    # 原論文と同じく Judd-Vos 補正した原色を使う (BT.709 原色)
    rgb2xyz = np.array([[40.9568, 35.5041, 17.9167],
                        [21.3389, 70.6743, 7.98680],
                        [1.86297, 11.4620, 91.2367]])
    T = xyz2lms @ rgb2xyz
    white, blue = T @ np.ones(3), T @ np.array([0, 0, 1.0])
    n = np.cross(white, blue)
    out = {}
    for name, k in (("protan", 0), ("deutan", 1)):
        P = np.eye(3)
        P[k] = -n / n[k]
        P[k, k] = 0
        out[name] = np.linalg.inv(T) @ P @ T
    return out


VIENOT = _vienot()


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def simulate(rgb255, vision, model="machado"):
    """sRGB(0-255) を指定した見え方の線形RGBに変換する。"""
    lin = srgb_to_linear(np.asarray(rgb255, float) / 255)
    if vision == "normal":
        return lin
    if vision == "gray":  # 輝度を保つ白黒化 (白黒コピーの理想化)
        y = lin @ M_RGB2XYZ[1]
        return np.repeat(y[..., None], 3, axis=-1)
    M = {"machado": MACHADO, "vienot": VIENOT}[model][vision]
    return np.clip(lin @ M.T, 0, 1)


def linear_to_lab(lin):
    t = (lin @ M_RGB2XYZ.T) / WHITE
    d = 6 / 29
    f = np.where(t > d ** 3, np.cbrt(t), t / (3 * d * d) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], axis=-1)


def linear_to_oklab100(lin):
    """OKLab を100倍した値。CIELABと独立な均等色空間として頑健性確認に使う。"""
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.4072456426, -0.4329032063]])
    return 100 * np.cbrt(lin @ M1.T) @ M2.T


def lab(rgb255, vision="normal", model="machado"):
    return linear_to_lab(simulate(rgb255, vision, model))


def ciede2000(lab1, lab2):
    L1, a1, b1 = np.moveaxis(np.asarray(lab1, float), -1, 0)
    L2, a2, b2 = np.moveaxis(np.asarray(lab2, float), -1, 0)
    Cm = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1, C2 = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1 = np.degrees(np.arctan2(b1, a1p)) % 360
    h2 = np.degrees(np.arctan2(b2, a2p)) % 360
    zero = C1 * C2 == 0
    dh = h2 - h1
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(zero, 0, dh)
    dL, dC = L2 - L1, C2 - C1
    dH = 2 * np.sqrt(C1 * C2) * np.sin(np.radians(dh / 2))
    Lb, Cb = (L1 + L2) / 2, (C1 + C2) / 2
    s = h1 + h2
    hb = np.where(np.abs(h1 - h2) <= 180, s / 2,
                  np.where(s < 360, (s + 360) / 2, (s - 360) / 2))
    hb = np.where(zero, s, hb)
    r = np.radians
    T = (1 - 0.17 * np.cos(r(hb - 30)) + 0.24 * np.cos(r(2 * hb))
         + 0.32 * np.cos(r(3 * hb + 6)) - 0.20 * np.cos(r(4 * hb - 63)))
    SL = 1 + 0.015 * (Lb - 50) ** 2 / np.sqrt(20 + (Lb - 50) ** 2)
    SC, SH = 1 + 0.045 * Cb, 1 + 0.015 * Cb * T
    RT = (-np.sin(r(60 * np.exp(-(((hb - 275) / 25) ** 2))))
          * 2 * np.sqrt(Cb ** 7 / (Cb ** 7 + 25.0 ** 7)))
    x, y, z = dL / SL, dC / SC, dH / SH
    return np.sqrt(np.maximum(x * x + y * y + z * z + RT * y * z, 0))


def composite(fg, transparency, bg):
    """手引き 表3-2 の4つ目の数値 (0-255の透過率) で前景を背景に重ねる。"""
    t = np.asarray(transparency, float)[..., None] / 255
    return np.asarray(fg, float) * (1 - t) + np.asarray(bg, float) * t


def contrast_with_black(rgb255):
    """WCAG 2.x の黒文字に対するコントラスト比。"""
    y = srgb_to_linear(np.asarray(rgb255, float) / 255) @ M_RGB2XYZ[1]
    return (y + 0.05) / 0.05
