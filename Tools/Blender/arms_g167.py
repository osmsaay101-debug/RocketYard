"""
G-167: the toolbox behind fix_clips_g167.py. Poses the shared body (audit_clips_g167.Body) over a whole clip at once; every array has the frames first.

Sculpt space: metres, z up, the face looks to -y, his left is +x. Turns by the right-hand rule: about x forward, about y to his left, about z to his left.
A bone's D is its turn against the rest pose (a T, palms down): the same D on both sides means the same thing mirrored only after `mirror`.
"""
import math

import numpy as np

import audit_clips_g167 as Q
import hand_g55 as H
from audit_clips_g167 import A, FING, SIDES, mat, quat, twist, unit

TAU = 2 * math.pi
SG = dict(Left=1, Right=-1)
AX = dict(x=A(1, 0, 0), y=A(0, 1, 0), z=A(0, 0, 1))
FRONT, BACK, UP, DOWN = A(0, -1, 0), A(0, 1, 0), A(0, 0, 1), A(0, 0, -1)


# ================================================================================================ numbers over time
def rot(axis, deg):
    a = unit(np.asarray(AX[axis] if isinstance(axis, str) else axis, np.float64))
    t = np.radians(np.asarray(deg, np.float64))
    a, t = np.broadcast_to(a, np.broadcast_shapes(a.shape[:-1], t.shape) + (3,)), np.broadcast_to(t, np.broadcast_shapes(a.shape[:-1], t.shape))
    x, y, z = np.moveaxis(a, -1, 0)
    o = np.zeros_like(x)
    K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    return np.eye(3) + np.sin(t)[..., None, None] * K + (1 - np.cos(t))[..., None, None] * (K @ K)


def basis(d, s):
    """Columns: d, s made square to it, their cross product."""
    d = unit(np.asarray(d, np.float64))
    s = np.asarray(s, np.float64)
    s = unit(s - d * (s * d).sum(-1, keepdims=True))
    d, s = np.broadcast_arrays(d, s)
    return np.stack([d, s, np.cross(d, s)], -1)


def turn2(d0, s0, d, s):
    """The turn that brings d0 to d and s0 as near as it can to s."""
    return basis(d, s) @ np.swapaxes(basis(d0, s0), -1, -2)


def swing(a, b):
    """The shortest turn from a to b."""
    a, b = np.broadcast_arrays(unit(np.asarray(a, np.float64)), unit(np.asarray(b, np.float64)))
    c = np.cross(a, b)
    s = np.linalg.norm(c, axis=-1)
    return rot(np.where(s[..., None] > 1e-9, c, A(1, 0, 0)), np.degrees(np.arctan2(s, (a * b).sum(-1))))


ap = lambda M, v: (M @ np.asarray(v, np.float64)[..., None])[..., 0]                                # matrix times vector, over the frames
tr = lambda M: np.swapaxes(M, -1, -2)
ease = lambda t: (lambda u: u * u * (3 - 2 * u))(np.clip(t, 0, 1))
wave = lambda u, c=1, ph=0.: np.sin(TAU * (c * u - ph))


def soft(x, sigma, loop):
    """Gauss over time; a loop's last frame is its first. sigma in frames."""
    if sigma <= 0:
        return x
    r = int(math.ceil(3 * sigma))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    n = len(x)
    i = np.arange(-r, n + r)
    if loop:
        i = i % (n - 1)
        y = x[i]
    else:                                                                                           # mirrored at the ends through the end point: a movement goes on as it was
        y = x[np.clip(np.abs(i), 0, n - 1)]
        hi = i > n - 1
        y[i < 0] = 2 * x[0] - y[i < 0]
        y[hi] = 2 * x[-1] - x[np.clip(2 * (n - 1) - i[hi], 0, n - 1)]
    out = sum(k[j] * y[j:j + n] for j in range(2 * r + 1))
    if loop:
        out[-1] = out[0]
    return out


def soft_rot(M, sigma, loop):
    q = quat(M)
    for f in range(1, len(q)):
        if q[f] @ q[f - 1] < 0:
            q[f] *= -1
    if loop and q[-1] @ q[0] < 0:
        return M
    return mat(soft(q, sigma, loop))


def envelope(x, r, loop):
    """The largest value within r frames, softened: never under x."""
    n = len(x)
    i = np.arange(n)[:, None] + np.arange(-r, r + 1)
    i = i % (n - 1) if loop else np.clip(i, 0, n - 1)
    return np.maximum(soft(x[i].max(1), r / 2, loop), x * .9)


def curve(keys, u, loop=False):
    """keys: [(time 0..1, value)], smooth through all of them; still at the ends unless it is a loop."""
    t = np.array([k[0] for k in keys], np.float64)
    v = np.array([np.atleast_1d(np.asarray(k[1], np.float64)) for k in keys])
    n = len(t)
    if n == 1:
        out = np.repeat(v, len(u), 0)
        return out[:, 0] if np.ndim(keys[0][1]) == 0 else out
    m = np.zeros_like(v)
    for i in range(n):
        if 0 < i < n - 1:
            a, b = (v[i] - v[i - 1]) / (t[i] - t[i - 1]), (v[i + 1] - v[i]) / (t[i + 1] - t[i])
        elif loop:
            a, b = (v[-1] - v[-2]) / (t[-1] - t[-2]), (v[1] - v[0]) / (t[1] - t[0])
        else:
            continue
        m[i] = np.where(a * b > 0, 2 * a * b / np.where(np.abs(a + b) < 1e-9, 1, a + b), 0)         # never beyond the keys
    u = np.clip(np.asarray(u, np.float64), t[0], t[-1])
    i = np.clip(np.searchsorted(t, u, "right") - 1, 0, n - 2)
    h = (t[i + 1] - t[i])
    s = ((u - t[i]) / h)[:, None]
    h = h[:, None]
    out = (2 * s ** 3 - 3 * s ** 2 + 1) * v[i] + (s ** 3 - 2 * s ** 2 + s) * h * m[i] + (-2 * s ** 3 + 3 * s ** 2) * v[i + 1] + (s ** 3 - s ** 2) * h * m[i + 1]
    return out[:, 0] if np.ndim(keys[0][1]) == 0 else out


def blend(M, N, w):
    """Turns: M at w = 0, N at w = 1."""
    a, b = quat(np.asarray(M)), quat(np.asarray(N))
    a, b = np.broadcast_arrays(a, b)
    d = (a * b).sum(-1, keepdims=True)
    b = np.where(d < 0, -b, b)
    th = np.arccos(np.clip(np.abs(d), 0, 1))
    w = np.asarray(w, np.float64)[..., None]
    s = np.sin(th)
    p, q = np.where(s > 1e-5, np.sin((1 - w) * th) / np.maximum(s, 1e-9), 1 - w), np.where(s > 1e-5, np.sin(w * th) / np.maximum(s, 1e-9), w)
    return mat(p * a + q * b)


def turns(keys, u):
    """keys: [(time, turn)] -> turns, eased from key to key"""
    t = [k[0] for k in keys]
    M = np.array([k[1] for k in keys])
    i = np.clip(np.searchsorted(t, u, "right") - 1, 0, len(t) - 2)
    t = np.array(t)
    return blend(M[i], M[i + 1], ease((u - t[i]) / (t[i + 1] - t[i])))


# ================================================================================================ finger poses
def pose(p):
    """"relaxed", "fist*.6+relaxed", or the angles themselves"""
    if isinstance(p, dict):
        return p
    if "*" not in p:
        return MORE.get(p) or H.POSES[p]
    a, rest = p.split("*")
    k, b = rest.split("+")
    P, S, k = pose(a), pose(b), float(k)
    return {f: tuple(x * k + y * (1 - k) for x, y in zip(P[f], S[f])) for f in FING}


MORE = {
    # the hand that hangs: fingers a little more bent towards the little one, thumb beside the index finger (the sketch the user approved)
    "loose": dict(Index=(16, 22, 13, -1), Middle=(22, 28, 16, 0), Ring=(27, 32, 18, 1), Pinky=(31, 33, 18, 3), Thumb=(10, -6, 8, 16, 14)),
    "carry": dict(Index=(26, 26, 14, 0), Middle=(28, 28, 15, 0), Ring=(30, 29, 15, 0), Pinky=(32, 29, 15, 1), Thumb=(4, 14, 14, 10, 10)),
    "belt": dict(Index=(26, 42, 20, 0), Middle=(30, 46, 22, 0), Ring=(34, 48, 22, 1), Pinky=(38, 48, 22, 3), Thumb=(-6, 16, 4, 6, 8)),
    "knee": dict(Index=(22, 26, 12, 2), Middle=(24, 28, 13, 0), Ring=(26, 30, 13, -1), Pinky=(28, 30, 14, -2), Thumb=(6, 6, 10, 12, 10)),
}
LAG = dict(Index=0., Middle=.012, Ring=.028, Pinky=.046, Thumb=.010)


def fingers_at(keys, u):
    """One pose at the time u; keys: a pose or [(time, pose)]"""
    if not isinstance(keys, (list, tuple)):
        return pose(keys)
    out = {}
    for f in FING:
        s = min(max(u - LAG[f], 0), 1) if u < 1 else 1
        i = max(j for j, k in enumerate(keys) if k[0] <= max(s, keys[0][0]))
        a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
        w = float(ease((s - a[0]) / max(b[0] - a[0], 1e-6))) if b is not a else 0.
        out[f] = tuple(x + (y - x) * w for x, y in zip(pose(a[1])[f], pose(b[1])[f]))
    return out


# ================================================================================================ the body over a whole clip
# (along the bone, how thick there). The new chest is wider than the shoulder joints stand apart: an upper arm that hangs always lies half in the side of the chest, its sleeve hides that
ST_UP, ST_HANG, ST_FO = ((.55, .0), (.78, .016), (.98, .036)), ((.78, .030), (.98, .032)), ((.22, .043), (.48, .043), (.74, .037), (.97, .034))


class Take:
    B = None                                                                                        # audit_clips_g167.Body
    arms = None

    def __len__(s):
        return s.n

    def __init__(s, clip, name=None):
        s.name, s.loop, s.n = name or clip.name, clip.loop, len(clip)
        s.G = s.B.fk(clip)
        s.u = np.arange(s.n) / max(s.n - 1, 1)
        s.t = np.arange(s.n) / 30.
        s.note = []

    @classmethod
    def new(cls, name, frames, loop):
        n = len(cls.B.names)
        turn = np.zeros((frames, n, 3, 3))
        for b, j in enumerate(cls.B.par):
            turn[:, b] = cls.B.R0[j].T @ cls.B.R0[b] if j >= 0 else cls.B.R0[b]
        return cls(Q.Clip(turn, np.repeat(cls.B.J["Hips"][None], frames, 0), loop, name))

    def clip(s):
        return s.B.clip_of(s.G, loop=s.loop, name=s.name)

    def i(s, b):
        return s.B.ix[b]

    def p(s, b):
        return s.G[:, s.i(b), :3, 3].copy()

    def D(s, b):
        return s.G[:, s.i(b), :3, :3] @ s.B.R0[s.i(b)].T

    def rel(s, b):
        """The bone's turn against its parent, both seen from the rest pose."""
        j = s.B.par[s.i(b)]
        return tr(s.G[:, j, :3, :3] @ s.B.R0[j].T) @ s.D(b)

    def spin(s, b, M):
        """Turns the bone and all below it about its own joint."""
        i, k = s.i(b), s.B.kids[s.i(b)]
        M = np.broadcast_to(M, (s.n, 3, 3))
        p = s.G[:, i, :3, 3].copy()
        X = s.G[:, k]
        X[..., :3, 3] = np.einsum("fij,fkj->fki", M, X[..., :3, 3] - p[:, None]) + p[:, None]
        X[..., :3, :3] = M[:, None] @ X[..., :3, :3]
        s.G[:, k] = X

    def face(s, b, D):
        s.spin(b, np.broadcast_to(D, (s.n, 3, 3)) @ tr(s.D(b)))

    def move(s, d):
        s.G[..., :3, 3] += np.broadcast_to(d, (s.n, 3))[:, None]

    # ---------------------------------------------------------------- trunk and legs
    def spine(s, chest, head, neck=.5, roll=(.25, .62, 1.)):
        """chest, head: turns against the rest pose. The three spine bones share the way from the hips to the chest."""
        h = s.D("Hips")
        for b, k in zip(("Spine", "Spine1", "Spine2"), roll):
            s.face(b, blend(h, chest, np.full(s.n, k)))
        s.face("Neck", blend(s.D("Spine2"), head, np.full(s.n, neck)))
        s.face("Head", head)

    def foot(s, side, at, D, knee=FRONT):
        """The ankle at `at`, the foot turned by D; the knee towards `knee`."""
        up, lo, en = side + "UpLeg", side + "Leg", side + "Foot"
        J = s.B.J
        a, b = np.linalg.norm(J[lo] - J[up]), np.linalg.norm(J[en] - J[lo])
        S = s.p(up)
        d = np.broadcast_to(at, (s.n, 3)) - S
        L = np.clip(np.linalg.norm(d, axis=1), .12, (a + b) * .9995)
        d = unit(d)
        k = np.broadcast_to(np.asarray(knee, np.float64), (s.n, 3))
        k = unit(k - d * (k * d).sum(1, keepdims=True))
        x = (a * a - b * b + L * L) / (2 * L)
        K = S + d * x[:, None] + k * np.sqrt(np.maximum(a * a - x * x, 0))[:, None]
        T = S + d * L[:, None]
        s.face(up, turn2(J[lo] - J[up], FRONT, K - S, k))
        s.face(lo, turn2(J[en] - J[lo], FRONT, T - K, k))
        s.face(en, D)

    # ---------------------------------------------------------------- hands
    def hand(s, side, keys, wave_=0., cycles=1, phase=0.):
        """Fingers from hand_g55's poses; a little life in them (degrees)."""
        sd = s.sides[0 if side == "Left" else 1]
        h = s.G[:, s.i(side + "Hand")] @ s.B.inv[s.i(side + "Hand")]
        last, D = None, None
        for f in range(s.n):
            p = fingers_at(keys, s.u[f])
            if wave_:
                q = {}
                for j, k in enumerate(FING):
                    w = wave_ * math.sin(TAU * (cycles * s.u[f] - .09 * j - phase - (.3 if side == "Left" else 0)))
                    v = p[k]
                    q[k] = (v[0] + .4 * w, v[1], v[2], v[3] + .5 * w, v[4] + .5 * w) if k == "Thumb" else (v[0] + .7 * w, v[1] + w, v[2] + .5 * w, v[3])
                p = q
            if p != last:
                D, last = H.deltas(p), p
            for i, nm in enumerate(H.NAMES[1:], 1):
                m = h[f] @ sd.matrix(D[i])
                b = s.i(side + nm)
                s.G[f, b] = m @ s.B.rest[b]
                if nm.endswith("3"):
                    e = s.i(side + nm[:-1] + "4")
                    s.G[f, e] = m @ s.B.rest[e]

    def palm(s, side, out=.045, along=.75):
        """The middle of the palm and its direction out of the palm."""
        w, m = s.p(side + "Hand"), s.p(side + "HandMiddle1")
        o = ap(s.D(side + "Hand"), DOWN)
        return w + (m - w) * along + o * out, o

    @staticmethod
    def aim(side, fingers, palm):
        """The hand's D when its fingers point along `fingers` and its palm looks to `palm`."""
        return turn2(unit(A(SG[side], -.07, -.02)), DOWN, np.asarray(fingers, np.float64), np.asarray(palm, np.float64))

    # ---------------------------------------------------------------- what is in the way
    def trees(s, side, f, what):
        other = "arm" + ("Right" if side == "Left" else "Left")
        return [s.B.tree(s.G[f], other if k == "arm" else k) for k in what]

    @staticmethod
    def signed(tree, P, far=.40):
        """Distance to a skin, negative inside; far away: far."""
        out = np.full(len(P), far)
        find = tree.find_nearest
        for i, p in enumerate(P):
            at, n, _, d = find(p, far)
            if at is not None:
                out[i] = -d if Q.inside(tree, p, at, n, d) else d
        return out

    def clavicle(s, side, to, k=.15, back=0., keep=0.):
        """The collar bone goes a little with the arm: up with a raised one, forward with one that reaches. back: degrees the shoulder is pulled back."""
        sg = SG[side]
        chest = s.D("Spine2")
        c0 = unit(s.B.J[side + "Arm"] - s.B.J[side + "Shoulder"])
        S = s.p("Spine2") + ap(chest, s.B.J[side + "Arm"] - s.B.J["Spine2"])
        d = to - S
        far = np.clip(np.linalg.norm(d, axis=1) / .5, 0, 1)[:, None]
        d = ap(tr(chest), unit(d))
        off = d - unit(A(.25 * sg, -.05, -.97))
        off = off * np.where(off < 0, [1., 1., .3], [1., .7, 1.]) * far
        R_ = swing(c0, unit(c0 + k * off)) @ rot("z", sg * back)
        s.face(side + "Shoulder", chest @ (blend(R_, s.rel(side + "Shoulder"), np.full(s.n, keep)) if keep else R_))

    def arm(s, side, W, D, pole=None, kp=.5, what=("body", "head", "legs"), clav=True, back=0., K=36, sigma=2., margin=.004, share=.5, sh=1., keep=0., sit=1., lim=.992, free=None, quiet=False):
        """The hand's wrist at W with the turn D; the elbow goes where nothing is in the way, as near as it can to `pole`, and where the joints are least wrung.
        free: degrees the forearm's part of the wringing may be given to the shoulder; sh: how much the shoulder minds being wrung."""
        B, n, sg = s.B, s.n, SG[side]
        W, D = np.broadcast_to(np.asarray(W, np.float64), (n, 3)).copy(), np.broadcast_to(D, (n, 3, 3)).copy()
        if clav:
            s.clavicle(side, W, back=back, keep=keep)
        J, a_ = B.J, s.arms
        S, C = s.p(side + "Arm"), s.D(side + "Shoulder")
        a, b = np.linalg.norm(J[side + "ForeArm"] - J[side + "Arm"]), np.linalg.norm(J[side + "Hand"] - J[side + "ForeArm"])
        v = W - S
        dist = np.linalg.norm(v, axis=1)
        L = np.clip(dist, .165, (a + b) * lim)
        l = unit(v)
        miss = np.abs(dist - L)
        if miss.max() > .004 and not quiet:
            s.note.append("%s hand %.1f cm short at %.2f s" % (side, 100 * miss.max(), s.t[miss.argmax()]))
        W = S + l * L[:, None]
        x = (a * a - b * b + L * L) / (2 * L)
        h = np.sqrt(np.maximum(a * a - x * x, 1e-8))
        chest = s.D("Spine2")
        pl = np.broadcast_to(np.asarray(pole if pole is not None else (.55 * sg, .55, -.8), np.float64), (n, 3))
        pl = ap(chest, unit(pl))
        flat = np.linalg.norm(np.cross(l, pl), axis=1)
        ref = np.where((flat > .25)[:, None], pl, ap(chest, unit(A(.35 * sg, 1, .1))))
        e1 = unit(ref - l * (ref * l).sum(1, keepdims=True))
        e2 = np.cross(l, e1)
        ph = TAU * np.arange(K) / K
        rad = h[:, None, None] * (np.cos(ph)[None, :, None] * e1[:, None] + np.sin(ph)[None, :, None] * e2[:, None])   # (n, K, 3) from the line to the elbow
        E = S[:, None] + (l * x[:, None])[:, None] + rad
        q = s._joints(side, S, E, W, D, C, share, sh, free)
        cost = q["cost"] + kp * flat[:, None] * (1 - (unit(rad) * unit(pl - l * (pl * l).sum(1, keepdims=True))[:, None]).sum(-1))
        up_ = ap(tr(chest)[:, None], q["u"])                                                        # the upper arm seen from the chest: not far behind the back, not across it
        cost += 6 * np.clip(up_[..., 1] - .62, 0, 1) ** 2 + 6 * np.clip(-sg * up_[..., 0] - .35, 0, 1) ** 2
        st = [S[:, None] + (E - S[:, None]) * k for k, _ in ST_UP] + [E + (W[:, None] - E) * k for k, _ in ST_FO]
        thick = [r for _, r in ST_UP + ST_FO]
        pen = np.zeros((n, K))
        for f in range(n):
            P = np.concatenate([c[f] for c in st]).tolist()
            for t in s.trees(side, f, what):
                g = s.signed(t, P).reshape(len(st), K)
                for j, r in enumerate(thick):
                    pen[f] += np.clip(r + margin - g[j], 0, .12) ** 2
        cost += pen * 3.2e3                                                                         # 1 cm deep: .3; 3 cm: 2.9
        path = s._path(cost, rad)
        ang = np.unwrap(ph[path])
        if s.loop:
            k = round((ang[-1] - ang[0]) / TAU)
            ang = ang - k * TAU * s.u
            ang[-1] = ang[0]
        ang = soft(ang, sigma, s.loop)
        rad = h[:, None] * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2)
        E = S + l * x[:, None] + rad
        q = s._joints(side, S, E[:, None], W, D, C, share, sh, free, sigma)
        s._put(side, q["U"][:, 0], q["F"][:, 0], D)
        return s

    def _put(s, side, U, F, D):
        i = [s.i(side + b) for b in ("Arm", "ForeArm", "Hand")]
        B, J = s.B, s.B.J
        S = s.p(side + "Arm")
        rel = s.G[:, i[2]].copy()
        E = S + ap(U, J[side + "ForeArm"] - J[side + "Arm"])
        W = E + ap(F, J[side + "Hand"] - J[side + "ForeArm"])
        for b, R_, p in zip(i, (U, F, D), (S, E, W)):
            s.G[:, b, :3, :3], s.G[:, b, :3, 3] = R_ @ B.R0[b], p
        T = s.G[:, i[2]] @ np.linalg.inv(rel)                                                       # the fingers go with the hand
        for k in B.kids[i[2]]:
            if k != i[2]:
                s.G[:, k] = T @ s.G[:, k]

    def _joints(s, side, S, E, W, D, C, share, sh, free, sigma=0.):
        """For elbows E (n, K, 3): the turns of upper arm and forearm and how much the joints mind."""
        a_, sg = s.arms, SG[side]
        up, fo, hi = a_.up[side], a_.fore[side], a_.hinge[side]
        u, f = unit(E - S[:, None]), unit(W[:, None] - E)
        c = np.cross(u, f)
        fl = np.degrees(np.arctan2(np.linalg.norm(c, axis=-1), (u * f).sum(-1)))
        U = turn2(up, hi, u, c)
        tau = twist(tr(C)[:, None] @ U, up)
        F0 = U @ swing(fo, ap(tr(U), f))
        T = twist(tr(F0) @ D[:, None], fo)
        mid = -70. * sg                                                                             # from palm down (0) a forearm turns the thumb up and over, hardly the other way
        T = mid + (T - mid + 180.) % 360. - 180.
        k = np.cos(np.radians(fl))
        m = 2 * share * (1 - share)
        d = (m * k * T - sh * .55 * tau) / (sh * .55 + m * k * k + 3.2 * np.sin(np.radians(fl)) ** 2 + .05)
        d = np.clip(d, -(free or 24), free or 24)
        if sigma:
            d = soft(d, sigma, s.loop)
        U = U @ rot(up, d)
        F0 = U @ swing(fo, ap(tr(U), f))
        T = twist(tr(F0) @ D[:, None], fo)
        T = mid + (T - mid + 180.) % 360. - 180.
        if sigma:
            T = soft(np.degrees(np.unwrap(np.radians(T), axis=0)), sigma * .6, s.loop)
        F = F0 @ rot(fo, T * share)
        bend = np.degrees(np.arccos(np.clip((f * ap(D, fo)[:, None]).sum(-1), -1, 1)))
        big = lambda x, a, w: np.clip(np.abs(x) - a, 0, None) ** 2 / w ** 2
        cost = .10 * (T / 60) ** 2 + 1.2 * big(T, 95, 45) + .10 * sh * ((tau + d) / 60) ** 2 + 1.2 * sh * big(tau + d, 70, 45) + 1.0 * big(bend, 38, 40) + .6 * big(fl, 125, 20)
        return dict(cost=cost, U=U, F=F, u=u, T=T, tau=tau + d, bend=bend, flex=fl)

    def _path(s, cost, rad, stiff=40.):
        """The cheapest way through (n, K) that does not jump; a loop ends where it began."""
        n, K = cost.shape
        if n == 1:
            return cost.argmin(1)
        step = [stiff * ((rad[f, None, :] - rad[f - 1, :, None]) ** 2).sum(-1) / .05 ** 2 * .1 for f in range(1, n)]    # (from, to)
        best = None
        starts = np.argsort(cost[0])[:8] if s.loop else [None]
        for st in starts:
            c = cost[0].copy()
            if st is not None:
                c = np.full(K, 1e9)
                c[st] = cost[0, st]
            back = np.zeros((n, K), np.int32)
            for f in range(1, n):
                m = c[:, None] + step[f - 1]
                back[f] = m.argmin(0)
                c = m.min(0) + cost[f]
            e = st if st is not None else int(c.argmin())
            if best is None or c[e] < best[0]:
                path = np.zeros(n, np.int32)
                path[-1] = e
                for f in range(n - 1, 0, -1):
                    path[f - 1] = back[f, path[f]]
                best = (c[e], path)
        return best[1]

    def push_out(s, side, W, D, what=("body", "head", "legs"), tol=.004, rounds=6, sigma=2.5, only=None, way=None):
        """Moves the wrist until the hand (as its fingers are now) is out of the body. way: the only direction it may go."""
        W = np.broadcast_to(np.asarray(W, np.float64), (s.n, 3)).copy()
        D = np.broadcast_to(D, (s.n, 3, 3))
        ids = s.B.probe[side]
        w0, h0 = s.p(side + "Hand"), s.D(side + "Hand")
        q = np.stack([(s.B.skin(s.G[f], ids) - w0[f]) @ h0[f] for f in range(s.n)])                 # seen from the hand
        T = [s.trees(side, f, what) for f in range(s.n)]
        total = np.zeros((s.n, 3))
        for r in range(rounds):
            c = np.zeros((s.n, 3))
            for f in range(s.n):
                P = q[f] @ D[f].T + W[f] + total[f]
                best = 0
                for t in T[f]:
                    for p in P.tolist():
                        at, nn, _, d = t.find_nearest(p, .3)
                        if at is None:
                            continue
                        g = tol + d if Q.inside(t, p, at, nn, d) else tol - d
                        if g > best:
                            best = g
                            c[f] = A(*nn) * g
                if way is not None and best:
                    w_ = way[f] if np.ndim(way) == 2 else way
                    c[f] = w_ * best / max(float(unit(c[f]) @ w_), .35)
            if np.abs(c).max() < 1e-3:
                break
            total = total + c
            total = soft(total, sigma, s.loop) if r < rounds - 1 else total
        if sigma:
            total = soft(total, sigma * .5, s.loop)
        m = np.linalg.norm(total, axis=1)
        if m.max() > .01:
            s.note.append("%s hand moved out by up to %.1f cm at %.2f s" % (side, 100 * m.max(), s.t[m.argmax()]))
        return W + total

    # ---------------------------------------------------------------- a free arm
    def hang(s, side, out=9., fwd=3., flex=22., inward=16., turn_=0., wrist=6., follow=.45, clear=True, back=4., tol=.006, what=("body", "legs"), solve=False, lean=0.):
        """The arm hangs or swings from the shoulder. out, fwd: degrees of the upper arm; flex: elbow; inward: how far the elbow's bend goes in front of the belly instead of straight ahead;
        turn_: the forearm's own turn (+ brings the thumb forward); wrist: the hand's bend towards the palm; follow: how much of the chest's lean it takes along.
        With `clear` the arm keeps so far out that it does not touch the body. -> what it has added to `out`"""
        B, sg, n = s.B, SG[side], s.n
        ar = lambda v: np.broadcast_to(np.asarray(v, np.float64), (n,)).astype(np.float64)
        out, fwd, flex, inward, turn_, wrist = map(ar, (out, fwd, flex, inward, turn_, wrist))
        chest = s.D("Spine2")
        fr = ap(chest, FRONT)
        yaw = np.degrees(np.arctan2(fr[:, 0], -fr[:, 1]))
        base = blend(rot("z", yaw), chest, np.full(n, follow))
        up, fo, hi = s.arms.up[side], s.arms.fore[side], s.arms.hinge[side]
        hb = np.cross(DOWN, up)                                                                     # bends the hand to its palm

        def pose_(o):
            U = base @ rot("x", -fwd) @ rot("y", sg * (90 - o)) @ rot(up, sg * inward)
            F = U @ rot(hi, flex) @ rot(fo, sg * turn_ * .5)
            return U, F, F @ rot(fo, sg * turn_ * .5) @ rot(hb, wrist)
        s.clavicle(side, s.p(side + "Shoulder") + base @ A(.3 * sg, 0, -.5), back=back)
        ids = B.probe[side]
        extra = np.zeros(n)
        if clear:
            T = [s.trees(side, f, what) for f in range(n)]
            S = s.p(side + "Arm")
            w0, h0 = s.p(side + "Hand"), s.D(side + "Hand")
            q = np.stack([(B.skin(s.G[f], ids) - w0[f]) @ h0[f] for f in range(n)])
            todo = np.ones(n, bool)
            for e in np.arange(0, 41, 2.):
                U, F, D = pose_(out + e)
                E = S + ap(U, B.J[side + "ForeArm"] - B.J[side + "Arm"])
                W = E + ap(F, B.J[side + "Hand"] - B.J[side + "ForeArm"])
                for f in np.where(todo)[0]:
                    P = [S[f] + (E[f] - S[f]) * k for k, _ in ST_HANG] + [E[f] + (W[f] - E[f]) * k for k, _ in ST_FO]
                    r = np.array([r for _, r in ST_HANG + ST_FO] + [0.] * q.shape[1])
                    P = [p.tolist() for p in P] + (q[f] @ D[f].T + W[f]).tolist()
                    if all((s.signed(t, P) - r).min() > tol for t in T[f]):
                        todo[f] = False
                extra[todo] = e + 2
                if not todo.any():
                    break
            extra = envelope(extra, 4, s.loop)
        U, F, D = pose_(out + extra)
        s._put(side, U, F, D)
        return extra


    # ---------------------------------------------------------------- places on the body, key poses
    def on(s, bone, p):
        """Where a point of the rest pose is when it goes with a bone; p: (3,) or (frames, 3)"""
        T = s.G[:, s.i(bone)] @ s.B.inv[s.i(bone)]
        return ap(T[:, :3, :3], np.broadcast_to(np.asarray(p, np.float64), (s.n, 3))) + T[:, :3, 3]

    def keep(s, side):
        return {b: s.rel(side + b) for b in ("Shoulder", "Arm", "ForeArm", "Hand")}

    def mix(s, side, was, w):
        """The arm's joints between `was` (w = 0) and as they are now (w = 1)."""
        now = s.keep(side)
        for b in ("Shoulder", "Arm", "ForeArm", "Hand"):
            j = s.B.par[s.i(side + b)]
            s.face(side + b, s.G[:, j, :3, :3] @ s.B.R0[j].T @ blend(was[b], now[b], w))

    def act(s, side, W, D, w=1., clear=("body", "head", "legs"), pole=None, bow=(0, 0, 0), **o):
        """From the hanging arm (as it is now) to the hand at W, D by the weight w (0..1 per frame) and back, in a bow round what is in the way."""
        w = np.broadcast_to(np.asarray(w, np.float64), (s.n,))
        was, w0, d0 = s.keep(side), s.p(side + "Hand"), s.D(side + "Hand")
        W = w0 + (np.broadcast_to(W, (s.n, 3)) - w0) * w[:, None] + A(*bow) * (4 * w * (1 - w))[:, None]
        D = blend(d0, np.broadcast_to(D, (s.n, 3, 3)), w)
        if clear:
            W = s.push_out(side, W, D, clear)
        s.arm(side, W, D, pole=pole, **o)
        if w.min() < .3:
            s.mix(side, was, ease(w / .3))
        return s

    def limb(s, side, keys, base="Spine2", follow=1., solve=True, clear=None, **o):
        """keys: [(time, dict(u=upper arm, f=forearm, h=fingers (f), p=palm))], directions as (outward, forward, up) seen from `base`."""
        sg = SG[side]
        v = lambda d: A(sg * d[0], -d[1], d[2])
        c = {}
        for q in "ufhp":
            c[q] = unit(curve([(t, unit(v(k.get(q, k["f"])))) for t, k in keys], s.u, s.loop))
        T = s.D(base)
        if follow < 1:
            T = blend(np.eye(3), T, np.full(s.n, follow))
        J = s.B.J
        a, b = np.linalg.norm(J[side + "ForeArm"] - J[side + "Arm"]), np.linalg.norm(J[side + "Hand"] - J[side + "ForeArm"])
        s.clavicle(side, s.p(side + "Arm") + ap(T, c["u"] * a + c["f"] * b), back=o.pop("back", 0))
        S = s.p(side + "Arm")
        E = S + ap(T, c["u"]) * a
        W, D = E + ap(T, c["f"]) * b, s.aim(side, ap(T, c["h"]), ap(T, c["p"]))
        if clear:
            W = s.push_out(side, W, D, clear)
        s.arm(side, W, D, pole=ap(tr(s.D("Spine2")), unit(E - (S + W) / 2)), clav=False, kp=o.pop("kp", .8), **o)
        return s


    # ---------------------------------------------------------------- hands that hold something, hands on a way
    def holding(s, side, what):
        """What the hand holds with that finger pose (hand_g55.hold), at rest: (its middle from the wrist, its own up: towards the thumb, its front)"""
        c, a, o = H.hold(what)
        sd = s.sides[0 if side == "Left" else 1]
        return sd.world(c) - s.B.J[side + "Hand"], sd.B @ a, sd.B @ o

    def gripped(s, side, what, at, axis, front, along=0.):
        """-> (wrist, turn) of the hand that holds the thing at `at` (the point `along` metres up from the middle of the hold), its up along `axis`, its front as much as possible along `front`"""
        c, a, o = s.holding(side, what)
        D = turn2(a, o, np.asarray(axis, np.float64), np.asarray(front, np.float64))
        return np.asarray(at, np.float64) - ap(D, c + a * along), D

    def held(s, side, what):
        """Where the thing in the hand is now: (middle, up, front), each (frames, 3)"""
        c, a, o = s.holding(side, what)
        D = s.D(side + "Hand")
        return s.p(side + "Hand") + ap(D, c), ap(D, a), ap(D, o)

    def knuckles(s, side):
        """At rest: from the wrist to the middle knuckle"""
        return unit(s.B.J[side + "HandMiddle1"] - s.B.J[side + "Hand"])

    def closed(s, side, at, axis, knuckles, what="grip"):
        """-> (wrist, turn) of the fist round a bar at `at` along `axis` (towards the thumb), the knuckles as much as possible towards `knuckles`: the frame of FRYHandRig::BodyGrip (+Z thumb, +X knuckles)"""
        c, a, _ = s.holding(side, what)
        D = turn2(a, s.knuckles(side), np.asarray(axis, np.float64), np.asarray(knuckles, np.float64))
        return np.asarray(at, np.float64) - ap(D, c), D

    def fist(s, side, what="grip"):
        """Where a bar in the fist is now: (middle, towards the thumb, where the knuckles point)"""
        c, a, _ = s.holding(side, what)
        D, n = s.D(side + "Hand"), s.knuckles(side)
        return s.p(side + "Hand") + ap(D, c), ap(D, a), ap(D, unit(n - a * (n @ a)))

    def on_bar(s, side, m, up, what="grip", roll=0., pole=None, every=1, rounds=3, still=False, **o):
        """The fist round a bar at m along up (towards the thumb). How it is rolled round the bar follows the forearm, so that the wrist stays as straight as the bar allows; roll: degrees more.
        still: one roll for the whole clip, as seen from the chest -> (wrist, turn)"""
        m, up = np.broadcast_to(np.asarray(m, np.float64), (s.n, 3)), unit(np.broadcast_to(np.asarray(up, np.float64), (s.n, 3)))
        i = np.arange(0, s.n, every)
        q = Take(Q.Clip(s.clip().turn[i], s.clip().hips[i], False, s.name), s.name)
        T = s.D("Spine2")
        c = unit(m[i] - q.p(side + "Arm"))
        for r in range(rounds):
            W, D = q.closed(side, m[i], up[i], ap(rot(up[i], roll), c), what)
            q.arm(side, W, D, pole=pole, quiet=True, sigma=2. if every == 1 else 0., **o)
            c = unit(m[i] - q.p(side + "ForeArm"))
            c = unit(c - up[i] * (c * up[i]).sum(1, keepdims=True))
        if still or every > 1:
            c = ap(T, unit(ap(tr(T[i]), c).mean(0)))
        else:
            c = unit(soft(c, 2., s.loop))
        return s.closed(side, m, up, ap(rot(up, roll), c), what)

    def rest_of(s, bone, p, f=0):
        """The rest-pose place of a point that is at p in frame f and goes with the bone (for `on`)"""
        i = s.i(bone)
        T = s.B.rest[i] @ np.linalg.inv(s.G[f, i])
        return T[:3, :3] @ np.asarray(p, np.float64) + T[:3, 3]

    def heading(s, bone="Spine2"):
        """The way the chest looks, as a turn about z only"""
        f = ap(s.D(bone), FRONT)
        return rot("z", np.degrees(np.arctan2(f[:, 0], -f[:, 1])))

    def way(s, side, keys, base="heading"):
        """keys: [(seconds, wrist, fingers, palm)] -> wrist and turn of the hand over the clip.
        base "heading": the wrist from where the shoulder is on the chest, (outward, forward, up) as the chest looks; "world": sculpt space; a bone's name: sculpt space of the rest pose, goes with that bone"""
        sg = SG[side]
        t = lambda q: min(q / max(s.t[-1], 1e-6), 1.)
        v = (lambda d: A(sg * d[0], -d[1], d[2])) if base == "heading" else (lambda d: A(*d))
        W = curve([(t(k[0]), v(k[1])) for k in keys], s.u, s.loop)
        f, p = (unit(curve([(t(k[0]), unit(v(k[i]))) for k in keys], s.u, s.loop)) for i in (2, 3))
        if base == "heading":
            T = s.heading()
            W = s.on("Spine2", s.B.J[side + "Arm"]) + ap(T, W)
        elif base == "world":
            T = np.eye(3)
        else:
            T, W = s.D(base), s.on(base, W)
        return W, s.aim(side, ap(T, f), ap(T, p))

    def weight(s, *keys):
        """[(seconds, value)], eased"""
        t, v = np.array([k[0] for k in keys], float), np.array([k[1] for k in keys], float)
        i = np.clip(np.searchsorted(t, s.t, "right") - 1, 0, len(t) - 2)
        return v[i] + (v[i + 1] - v[i]) * ease((s.t - t[i]) / (t[i + 1] - t[i]))

    def seconds(s, *keys):
        """[(seconds, value)] -> the same for `curve` and `hand` (0..1 of the clip)"""
        return [(min(k[0] / s.t[-1], 1.), k[1]) for k in keys]


# ================================================================================================ heavier bodies
# By height (cm, rest pose): how far trunk and hips reach from their middle (side, front, back), and what fat, belly and bulk of the look add. The same table and the same steps as
# FAnimNode_RYCharacter::KeepArmsOffBody (RYCharacterAnimInstance.cpp): the game does it to every clip that goes through its graph; clips that are played alone (the sellers') need it baked in
GIRTH = np.array([
    [42, 22.5, 9.0, 7.9, 3.2, 3.5, 2.6, 0, 0, 0, .9, 1.0, .8], [50, 22.2, 8.6, 7.7, 3.2, 3.4, 2.5, 0, 0, 0, .9, .9, .7], [55, 22.4, 12.2, 11.1, 3.5, 4.0, 3.2, 0, .2, 0, .8, 1.0, .8],
    [62, 23.1, 17.1, 16.8, 5.2, 5.3, 3.3, 0, 1.5, 0, .5, 0, .6], [70, 25.2, 22.1, 19.2, 8.7, 8.9, 3.3, .5, 6.9, 0, .5, .2, .6], [78, 26.7, 19.4, 19.0, 8.8, 9.1, 1.9, .1, 8.8, 0, .9, .9, .6],
    [86, 25.7, 20.0, 19.0, 6.6, 7.6, 1.7, 0, 6.0, 0, 1.7, 2.4, 1.2], [94, 22.8, 20.2, 20.2, 3.9, 6.2, 1.6, .3, 2.4, 0, 2.4, 3.6, 2.4], [102, 20.8, 17.1, 20.1, 2.3, 3.2, 1.5, 0, .3, 0, 3.1, 3.3, 2.7],
    [110, 20.1, 12.6, 17.9, 1.5, 1.7, 1.9, 0, 0, 0, 2.6, 2.3, 3.3], [116, 18.1, 9.8, 14.5, 1.9, 2.2, 3.2, 0, 0, 0, 3.3, 2.7, 4.2], [123, 16.0, 9.8, 14.0, 0, 0, 0, 0, 0, 0, 0, 0, 0]]) / 100
LEAST = (.0, .02, .02, .01, .0, .0, .0)                                                           # held things: never nearer to the trunk's skin than that
TIPS = ("HandMiddle1", "HandMiddle4", "HandThumb4", "HandPinky4")
FREE, THICK = (.05, .045, .035, .03, .015, .015, .015), (.045, .030, .005, .010, 0, 0, 0)          # elbow, middle of the forearm, wrist, knuckles, tips of three fingers


def off_body(B, G, fat=0., belly=0., bulk=0., rounds=9, held=0., lift=(0, 0, 0)):
    """Poses (frames, bones, 4, 4) with the arms as far off a heavier body as they were off the plain one, and out of the thighs. Hands close together go the same way.
    held: 1 with a machine, a crate or a tool in both hands: they stay together, and out of the trunk in any case. lift: held things come up first (crouching)."""
    G, i, sides = G.copy(), B.ix, ("Left", "Right")
    n_ = lambda v: np.linalg.norm(v, axis=-1)
    go_ = lambda M, v: np.einsum("fij,fj->fi", M, v)
    table = lambda z, c: np.stack([np.interp(z, GIRTH[:, 0], GIRTH[:, c + q]) for q in range(3)], -1)
    T = G[:, i["Spine"]] @ np.linalg.inv(B.rest[i["Spine"]])                                        # rest pose -> posed
    Ti = np.linalg.inv(T)
    to = lambda p: go_(Ti[:, :3, :3], p) + Ti[:, :3, 3]
    out = lambda v: go_(T[:, :3, :3], v)
    legs = [(G[:, i[q + "UpLeg"], :3, 3], G[:, i[q + "Leg"], :3, 3]) for q in sides]

    def skin(p, grown):
        w = table(p[:, 2], 1) + ((fat * table(p[:, 2], 4) + belly * table(p[:, 2], 7) + bulk * table(p[:, 2], 10)) if grown else 0)
        v = p[:, :2] - A(0, .07)
        r = np.maximum(n_(v), 1e-6)
        u = v / r[:, None]
        return r, u, 1 / np.sqrt((u[:, 0] / w[:, 0]) ** 2 + (u[:, 1] / np.where(u[:, 1] < 0, w[:, 1], w[:, 2])) ** 2)

    def between(a, b, part=None):
        a, b = a / n_(a)[:, None], b / n_(b)[:, None]
        if part is not None:
            b = a + (b - a) * part[:, None]
            b /= n_(b)[:, None]
        v, c = np.cross(a, b), (a * b).sum(1)
        M = np.zeros((len(a), 3, 3))
        M[:, 0, 1], M[:, 0, 2], M[:, 1, 0], M[:, 1, 2], M[:, 2, 0], M[:, 2, 1] = -v[:, 2], v[:, 1], v[:, 2], -v[:, 0], -v[:, 1], v[:, 0]
        return np.eye(3) + M + M @ M / (1 + c)[:, None, None]

    def points(a, W, E):
        y = yaw(a, W)
        return [E, (E + W) / 2, W] + [W + go_(y, v) for v in a.tips]

    def yaw(a, W):
        """A hand that lies on the belly goes on facing it on its way round"""
        u = skin(to(W), False)[1]
        t = (np.arctan2(u[:, 1], u[:, 0]) - np.arctan2(a.u0[:, 1], a.u0[:, 0]) + math.pi) % TAU - math.pi
        c, z = np.cos(t * a.near), np.sin(t * a.near)
        M = np.zeros((len(t), 3, 3))
        M[:, 0, 0], M[:, 0, 1], M[:, 1, 0], M[:, 1, 1], M[:, 2, 2] = c, -z, z, c, 1
        return T[:, :3, :3] @ M @ T[:, :3, :3].transpose(0, 2, 1)

    def solve(a, W, pole):
        w = W - a.S
        d = n_(w)
        e, d = w / d[:, None], np.clip(d, abs(a.up - a.low) + 1e-4, (a.up + a.low) * .999)
        x, q = (a.up ** 2 - a.low ** 2 + d ** 2) / (2 * d), pole - a.S
        q = q - e * (q * e).sum(1)[:, None]
        a.E, a.W = a.S + e * x[:, None] + q / np.maximum(n_(q), 1e-6)[:, None] * np.sqrt(np.maximum(0, a.up ** 2 - x ** 2))[:, None], a.S + e * d[:, None]

    def together(v):
        most = np.where((n_(v[0]) > n_(v[1]))[:, None], v[0], v[1])
        return [q + (most - q) * pair[:, None] for q in v]

    def within():
        """One arm is too short: the other hand waits for it"""
        for _ in range(3):
            back = [(a.S - a.to) / n_(a.to - a.S)[:, None] * np.maximum(0, n_(a.to - a.S) - (a.up + a.low) * .998)[:, None] for a in arms]
            for a, v in zip(arms, together(back)):
                a.to = a.to + v
    arms = [type("Arm", (), {})() for _ in sides]
    at = lambda s, b: G[:, i[s + b], :3, 3].copy()
    gap = n_(at("Left", "Hand") - at("Right", "Hand"))
    pair = np.maximum(1 - np.clip((gap - .28) / .08, 0, 1), held * (1 - np.clip((gap - .48) / .10, 0, 1)))
    for a, s in zip(arms, sides):
        a.S, a.E0, a.W0 = at(s, "Arm"), at(s, "ForeArm"), at(s, "Hand")
        a.E, a.W, a.up, a.low, a.tips = a.E0, a.W0, n_(a.E0 - a.S), n_(a.W0 - a.E0), [at(s, b) - a.W0 for b in TIPS]
        a.aside = out(np.repeat([[SG[s], 0., 0.]], len(G), 0))
        r0, a.u0, g0 = skin(to(a.W0), False)
        a.near = (1 - np.clip((r0 - g0 - .04) / .06, 0, 1)) * (1 - pair)
        room = [np.minimum(f, (lambda q: q[0] - q[2])(skin(to(q), False))) for q, f in zip(points(a, a.W0, a.E0), FREE)]
        a.keep = [q + (np.maximum(q, l) - q) * held for q, l in zip(room, LEAST)]
        if any(lift):
            solve(a, a.W0 + A(*lift), a.E0 + A(*lift) / 2)
    for _ in range(rounds):
        for a in arms:
            need = []
            for k, q in enumerate(points(a, a.W, a.E)):
                r, u, g = skin(to(q), True)
                v = out(np.concatenate([u * np.maximum(0, g + a.keep[k] - r)[:, None], np.zeros((len(r), 1))], 1))
                for p, b in legs:
                    ab = b - p
                    t = np.clip(((q - p) * ab).sum(1) / (ab * ab).sum(1), 0, 1)
                    w = q - p - ab * t[:, None]
                    d = np.maximum(n_(w), 1e-5)
                    v = v + w / d[:, None] * np.maximum(0, .097 - .015 * t + fat * (.035 - .01 * t) + THICK[k] - d)[:, None]
                need.append(v)
            most = np.stack([n_(v) for v in need[2:]])
            a.step = np.take_along_axis(np.stack(need[2:]), most.argmax(0)[None, :, None], 0)[0] + need[1] / 2
            a.goal, a.pole, a.way = a.E + need[0], a.E + need[0] + need[1], need[0] / np.maximum(n_(need[0]), 1e-6)[:, None]
        for a, v in zip(arms, together([a.step for a in arms])):
            W = a.W + v
            W = W + a.aside * (2 * np.maximum(0, n_(W - a.S) - (a.up + a.low) * .999) * (1 - pair))[:, None]      # too far in front of a big belly: round to its side
            a.to = W
        within()
        for a in arms:
            solve(a, a.to, a.pole)
            a.rest = a.way * np.maximum(0, ((a.goal - a.E) * a.way).sum(1))[:, None]                 # the elbow cannot get away while the wrist stays
        for a, v in zip(arms, together([a.rest for a in arms])):
            a.to = a.W + v
        within()
        for a in arms:
            solve(a, a.to, a.E + a.rest)
    for a, s in zip(arms, sides):
        fore, hand = between(a.W0 - a.E0, a.W - a.E), yaw(a, a.W) @ between(a.W0 - a.E0, a.W - a.E, .5 * (1 - pair))        # the hand takes half of the forearm's turn
        G[:, i[s + "Arm"], :3, :3] = between(a.E0 - a.S, a.E - a.S) @ G[:, i[s + "Arm"], :3, :3]
        G[:, i[s + "ForeArm"], :3, :3] = fore @ G[:, i[s + "ForeArm"], :3, :3]
        G[:, i[s + "ForeArm"], :3, 3] = a.E
        for b in B.kids[i[s + "Hand"]]:
            G[:, b, :3, 3] = a.W + go_(hand, G[:, b, :3, 3] - a.W0)
            G[:, b, :3, :3] = hand @ G[:, b, :3, :3]
    return G


def setup(body, arms):
    Take.B, Take.arms = body, arms
    Take.sides = H.sides(body.J)
    body.probe = {}
    rs = np.random.RandomState(3)
    for s, _ in SIDES:
        ids = body.test[s]
        hand = ids[np.abs(body.V[ids, 0]) > abs(body.J[s + "Hand"][0]) + .01]
        body.probe[s] = np.sort(rs.choice(hand, min(len(hand), 170), False))
