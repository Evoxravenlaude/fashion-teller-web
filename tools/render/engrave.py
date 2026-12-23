"""Side-walk renders -> an engraving: lines that swell with the shade and bend with the form, cross-hatched in the dark, a firm outline."""
import sys, os, numpy as np, cv2
SRC = 'out/side/'; INK = (0x66, 0x2C, 0x1E)                      # BGR
def one(f, H=300, K=3):
    im = cv2.imread(f, cv2.IMREAD_UNCHANGED).astype(np.float32); a = im[..., 3] / 255; l = (im[..., 0] * .11 + im[..., 1] * .59 + im[..., 2] * .30) / 255
    l = np.where(a > .02, l, .95); h = H * K; w = int(im.shape[1] * h / im.shape[0]); a = cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC).clip(0, 1); l = cv2.resize(l, (w, h), interpolation=cv2.INTER_CUBIC)
    det = l - cv2.GaussianBlur(l, (0, 0), 14); t = np.clip((l + det * 1.1), 0, 1); s = np.sqrt(t); lo, hi = np.percentile(s[a > .6], [3, 97]); t = np.clip((s - lo) / (hi - lo + 1e-3), 0, 1) * .86 + .06
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); form = cv2.GaussianBlur(l * a, (0, 0), 9) * 26 + cv2.GaussianBlur(a, (0, 0), 16) * 20          # the lines ride over the body
    P = 9.0; ph = (y + form + x * .16) % P / P; d1 = np.abs(ph - .5) * 2; w1 = np.clip(1.02 - t * 1.22, 0, 1); ink = np.clip((d1 - (1 - w1)) * 4 + .5, 0, 1) * (w1 > .03)
    ph2 = (x * .72 - y * .69 + form * .5) % 9.5 / 9.5; d2 = np.abs(ph2 - .5) * 2; w2 = np.clip(.52 - t * 1.25, 0, 1); ink = np.maximum(ink, np.clip((d2 - (1 - w2)) * 4 + .5, 0, 1) * (w2 > .03))
    ga = cv2.morphologyEx(a, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))); e = cv2.Canny((np.clip(cv2.GaussianBlur(l, (0, 0), 3), 0, 1) * 255).astype(np.uint8), 14, 34).astype(np.float32) / 255; e = cv2.GaussianBlur(cv2.dilate(e, np.ones((2, 2))), (0, 0), .8) * (cv2.erode(a, np.ones((9, 9))) > .5)
    ink = np.maximum(np.maximum(ink * (a > .5), np.clip(ga * 1.4, 0, 1)), np.clip(e * 1.2, 0, 1)); al = np.maximum(ink, 0)
    paper = (a > .5).astype(np.float32); al = np.clip(ink, 0, 1); A = np.maximum(al, paper)                                                            # paper behind the lines, so figures cover one another
    out = np.zeros((h, w, 4), np.float32); pc = np.array([0xDC, 0xEC, 0xF3], np.float32); ic = np.array(INK, np.float32)
    out[..., :3] = pc * (1 - al[..., None]) + ic * al[..., None]; out[..., 3] = A * 255
    pm = out.copy(); pm[..., :3] *= A[..., None]; sm = cv2.resize(pm, (w // K, H), interpolation=cv2.INTER_AREA); aa = sm[..., 3:] / 255; sm[..., :3] = np.where(aa > 1e-3, sm[..., :3] / np.maximum(aa, 1e-3), 0); return sm.clip(0, 255).astype(np.uint8)
if __name__ == '__main__':
    k = sys.argv[1]; F = [one(f'{SRC}{k}-{int(i):02d}.png') for i in sys.argv[3].split(',')] if len(sys.argv) > 3 else [one(f'{SRC}{k}-{i:02d}.png') for i in range(16)]
    al = np.max([f[..., 3] for f in F], 0); xs = np.where(al.max(0) > 8)[0]; x0, x1 = max(0, xs[0] - 3), min(al.shape[1], xs[-1] + 4); F = [f[:, x0:x1] for f in F]; cv2.imwrite(sys.argv[2], np.concatenate(F, 1)); print(k, F[0].shape)
