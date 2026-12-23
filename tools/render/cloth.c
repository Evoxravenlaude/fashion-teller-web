// XPBD cloth, small steps. Collides with a moving body given as a dense shell of points with normals; optional self-collision.
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef float f; typedef struct { f x, y, z; } v3;
#define N_ 1048576
static inline unsigned H(int i, int j, int k) { return ((unsigned)(i * 73856093) ^ (unsigned)(j * 19349663) ^ (unsigned)(k * 83492791)) & (N_ - 1); }
static int *head = 0, *nxt = 0, *head2 = 0, *nxt2 = 0; static int cap = 0;
static void need(int n) { if (!head) { head = malloc(N_ * 4); head2 = malloc(N_ * 4); } if (n > cap) { cap = n * 2; nxt = realloc(nxt, cap * 4); nxt2 = realloc(nxt2, cap * 4); } }
/* one frame (dt) in `sub` steps.  x,p(prev) n*3; w inverse mass (0 = placed); pin0/pin1: where placed points are at the start and end of the frame
   e: constraints a,b,rest,compliance,type(0 both ways, 1 only when too long)   body shell b0->b1 (m*3), normals bn, usable mask by side bs (-1 front,+1 back,0 any) */
void frame(int n, f *X, f *V, const f *w, const f *p0, const f *p1, int ne, const int *ea, const int *eb, const f *er, const f *ec, const int *et, int m, const f *b0, const f *b1, const f *bn, f margin, f fric, f g, f drag, f dt, int sub, int iters, int nself, const int *selfon, f thick, const f *flat, const int *side, const f *air) {
  need(m > n ? m : n); f h = dt / sub, *P = malloc(n * 12), *B = malloc(m * 12); f cs = .024f, ic = 1 / cs, cs2 = thick * 1.0f, ic2 = 1 / cs2; f vmax = .35f * cs / h;
  for (int s = 0; s < sub; s++) {
    f t = (s + 1.f) / sub; memcpy(P, X, n * 12);
    for (int i = 0; i < n; i++) { f *x = X + 3 * i, *v = V + 3 * i; if (w[i] == 0) { for (int k = 0; k < 3; k++) x[k] = p0[3*i+k] + (p1[3*i+k] - p0[3*i+k]) * t; continue; } v[2] -= g * h; f d = 1 - drag * h; if (d < 0) d = 0; for (int k = 0; k < 3; k++) { v[k] = v[k] * d + air[k] * h; } f sp = sqrtf(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]); if (sp > vmax) for (int k = 0; k < 3; k++) v[k] *= vmax / sp; for (int k = 0; k < 3; k++) x[k] += v[k] * h; }
    for (int i = 0; i < m * 3; i++) B[i] = b0[i] + (b1[i] - b0[i]) * t;
    memset(head, 255, N_ * 4); for (int i = 0; i < m; i++) { unsigned k = H((int)floorf(B[3*i] * ic), (int)floorf(B[3*i+1] * ic), (int)floorf(B[3*i+2] * ic)); nxt[i] = head[k]; head[k] = i; }
    f ih2 = 1 / (h * h);
    for (int it = 0; it < iters; it++) {
      for (int q = 0; q < ne; q++) { int c = (it & 1) ? ne - 1 - q : q; int a = ea[c], b = eb[c]; f wa = w[a], wb = w[b]; if (wa + wb == 0) continue; f *A = X + 3 * a, *D = X + 3 * b; f dx = A[0]-D[0], dy = A[1]-D[1], dz = A[2]-D[2]; f l = sqrtf(dx*dx+dy*dy+dz*dz) + 1e-9f, C = l - er[c]; if (et[c] == 1 && C <= 0) continue; if (et[c] == 2 && C >= 0) continue; f lam = -C / (wa + wb + ec[c] * ih2) / l; A[0] += dx*lam*wa; A[1] += dy*lam*wa; A[2] += dz*lam*wa; D[0] -= dx*lam*wb; D[1] -= dy*lam*wb; D[2] -= dz*lam*wb; }
      // the body
      for (int i = 0; i < n; i++) { if (w[i] == 0) continue; f *x = X + 3 * i; int ci = (int)floorf(x[0]*ic), cj = (int)floorf(x[1]*ic), ck = (int)floorf(x[2]*ic); f bd = 1e9f; int bi = -1;
        for (int a = -1; a < 2; a++) for (int b = -1; b < 2; b++) for (int c = -1; c < 2; c++) for (int j = head[H(ci+a, cj+b, ck+c)]; j >= 0; j = nxt[j]) { f dx = x[0]-B[3*j], dy = x[1]-B[3*j+1], dz = x[2]-B[3*j+2], d = dx*dx+dy*dy+dz*dz; if (d < bd) { bd = d; bi = j; } }
        if (bi < 0 || bd > cs * cs * 1.6f) continue; const f *nn = bn + 3 * bi; f dd = (x[0]-B[3*bi])*nn[0] + (x[1]-B[3*bi+1])*nn[1] + (x[2]-B[3*bi+2])*nn[2]; f pen = margin - dd; if (pen <= 0) continue; if (pen > .012f) pen = .012f;
        x[0] += nn[0]*pen; x[1] += nn[1]*pen; x[2] += nn[2]*pen;
        // friction against the body's own movement
        f mv[3] = { (b1[3*bi]-b0[3*bi])/sub, (b1[3*bi+1]-b0[3*bi+1])/sub, (b1[3*bi+2]-b0[3*bi+2])/sub }; f rx = x[0]-P[3*i]-mv[0], ry = x[1]-P[3*i+1]-mv[1], rz = x[2]-P[3*i+2]-mv[2]; f rn = rx*nn[0]+ry*nn[1]+rz*nn[2]; rx -= rn*nn[0]; ry -= rn*nn[1]; rz -= rn*nn[2]; f rl = sqrtf(rx*rx+ry*ry+rz*rz) + 1e-9f, k = fric * pen / rl; if (k > 1) k = 1; x[0] -= rx*k; x[1] -= ry*k; x[2] -= rz*k; }
    }
    if (nself && (s % 2 == 0)) {
      memset(head2, 255, N_ * 4); for (int i = 0; i < n; i++) { if (!selfon[i]) continue; f *x = X + 3 * i; unsigned k = H((int)floorf(x[0]*ic2), (int)floorf(x[1]*ic2), (int)floorf(x[2]*ic2)); nxt2[i] = head2[k]; head2[k] = i; }
      for (int i = 0; i < n; i++) { if (!selfon[i]) continue; f *x = X + 3 * i; int ci = (int)floorf(x[0]*ic2), cj = (int)floorf(x[1]*ic2), ck = (int)floorf(x[2]*ic2);
        for (int a = -1; a < 2; a++) for (int b = -1; b < 2; b++) for (int c = -1; c < 2; c++) for (int j = head2[H(ci+a, cj+b, ck+c)]; j >= 0; j = nxt2[j]) { if (j <= i) continue; f *y = X + 3 * j; f dx = x[0]-y[0], dy = x[1]-y[1], dz = x[2]-y[2], d2 = dx*dx+dy*dy+dz*dz; if (d2 >= thick*thick || d2 < 1e-12f) continue; f fx = flat[2*i]-flat[2*j], fz = flat[2*i+1]-flat[2*j+1], fr = fx*fx+fz*fz; f lim = thick; if (fr < thick*thick*2.6f) { if (side[i] == side[j] || side[i] == 0 || side[j] == 0) continue; }
          f wa = w[i], wb = w[j]; if (wa + wb == 0) continue; f d = sqrtf(d2), k = (lim - d) / d / (wa + wb) * .5f; x[0] += dx*k*wa; x[1] += dy*k*wa; x[2] += dz*k*wa; y[0] -= dx*k*wb; y[1] -= dy*k*wb; y[2] -= dz*k*wb; } }
    }
    for (int i = 0; i < n * 3; i++) V[i] = (X[i] - P[i]) / h;
  }
  free(P); free(B);
}
