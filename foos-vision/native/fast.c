/* The slowest calculation of the tracker: how well does the picture fit a figure at every angle?
   The same as Tracker._angles in foos/tracker.py, which stays the reference (tests/check_fast.py compares them).
   Build: python native/build.py */
#include <math.h>
#include <stdint.h>
#include <string.h>

#ifndef NAME
#define NAME(x) x
#endif
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
#define MOST 512                       /* points of one figure: 43 x 7 = 301 */

/* exp and log that the compiler can work out for 8 numbers at once; wrong by less than 0.00001 */
static inline float fexp(float x)
{
    x = x < -80.f ? -80.f : x;
    float z = x * 1.44269504f, k = floorf(z + .5f), f = (z - k) * .69314718f, r;
    float p = 1.f + f * (1.f + f * (.5f + f * (.16666667f + f * (.041666667f + f * .0083333333f))));
    int32_t i = ((int32_t)k + 127) << 23;
    memcpy(&r, &i, 4);
    return p * r;
}
static inline float flog(float x)
{
    int32_t i, e;
    float m;
    memcpy(&i, &x, 4);
    e = (i - 0x3f3504f3) >> 23;
    i -= e << 23;
    memcpy(&m, &i, 4);                 /* 0.707 to 1.414 */
    float s = (m - 1.f) / (m + 1.f), q = s * s;
    return (float)e * .69314718f + 2.f * s * (1.f + q * (.33333333f + q * (.2f + q * (.14285714f + q * .11111111f))));
}
static inline float fadd(float a, float b)      /* log(exp(a) + exp(b)) */
{
    float hi = a > b ? a : b, d = a > b ? a - b : b - a;
    return hi + flog(1.f + fexp(-d));
}

/* Where in the picture is every sampled point of the n figures, at the T angles idx? uv: n*T, V*X, 2 */
API void NAME(where)(int n, int T, int V, int X, const int64_t *idx, const float *xf, const float *XO, const float *foot, const float *leg,
                     const float *cam, const float *g, float *uv)
{
    const float r0 = g[0], r1 = g[1], r2 = g[2], f = g[3], k1 = g[4], cx = g[5], cy = g[6];
    const int P = V * X;
    for (int a = 0; a < n; a++)
        for (int i = 0; i < T; i++) {
            const float *l = leg + idx[i] * P, *c = cam + idx[i] * P * 3;
            float *o = uv + (int64_t)(a * T + i) * P * 2, xs[MOST];
            for (int p = 0; p < P; p++)
                xs[p] = xf[a] + XO[p % X] + foot[a] * l[p];
            for (int p = 0; p < P; p++) {
                float x = xs[p], d = 1.f / (r2 * x + c[3 * p + 2]);
                float u = (r0 * x + c[3 * p]) * d, v = (r1 * x + c[3 * p + 1]) * d, s = f * (1.f + k1 * (u * u + v * v));
                o[2 * p] = u * s + cx;
                o[2 * p + 1] = v * s + cy;
            }
        }
}

/* Average log-likelihood of every angle in idx.
   lab: the picture at the points uv. local: colour of the empty field, one value for lk x lk points of the picture */
API void NAME(fit)(int n, int T, int V, int X, const int64_t *idx, const uint8_t *lab, const float *uv, const float *local, int H, int W, float lk,
                   const float *xf, const float *XO, const float *w, const int32_t *surf, const float *mean, const float *isd, const float *lognorm,
                   const float *lit, const float *sh_w, const float *sh_t, const float *kx, float camx, float lampx, float shade, double *out)
{
    const int P = V * X;
    const float lc = 1.7439688f /* log(2.2 * 2.6) */, l6 = 4.7917595f /* log(6) + 3 */, back = 1.f / lk;
    float b0[MOST], b1[MOST], b2[MOST], li[MOST], m[MOST];
    for (int p = 0; p < P; p++)
        li[p] = lit[p / X];
    for (int i = 0; i < T; i++) {
        const int64_t k = idx[i] * P;
        const float *kw = w + k, *km = mean + 3 * k, *ks = isd + 3 * k, *kn = lognorm + k;
        const int32_t *kb = surf + k;
        out[i] = 0;
        for (int a = 0; a < n; a++) {
            const uint8_t *q = lab + (int64_t)(a * T + i) * P * 3;
            const float *u = uv + (int64_t)(a * T + i) * P * 2;
            for (int p = 0; p < P; p++) {               /* the empty field at this place */
                float px = (u[2 * p] - .5f * lk) * back, py = (u[2 * p + 1] - .5f * lk) * back;
                px = px < 0 ? 0 : px > W - 1 ? W - 1 : px;
                py = py < 0 ? 0 : py > H - 1 ? H - 1 : py;
                int x0 = (int)px, y0 = (int)py;
                x0 = x0 > W - 2 ? W - 2 : x0;
                y0 = y0 > H - 2 ? H - 2 : y0;
                float fx = px - x0, fy = py - y0, c1 = fx * (1 - fy), c0 = 1 - fy - c1, c3 = fx * fy, c2 = fy - c3;
                const float *s = local + 3 * ((int64_t)y0 * W + x0), *t = s + 3 * W;
                b0[p] = c0 * s[0] + c1 * s[3] + c2 * t[0] + c3 * t[3];
                b1[p] = c0 * s[1] + c1 * s[4] + c2 * t[1] + c3 * t[4];
                b2[p] = c0 * s[2] + c1 * s[5] + c2 * t[2] + c3 * t[5];
            }
            for (int v = 0, p = 0; v < V; v++) {        /* 1 = in the shadow of this figure */
                const float sw = sh_w[idx[i] * V + v], st = sh_t[idx[i] * V + v];
                for (int j = 0; j < X; j++, p++) {
                    float g = camx + (xf[a] + XO[j] - camx) * kx[v], e = (sw + .003f - fabsf(g * (1 - st) + st * lampx - xf[a])) * (1.f / .006f);
                    m[p] = sw > 0 ? (e < 0 ? 0 : e > 1 ? 1 : e) : 0;
                }
            }
            float sum = 0, all = 0;
            for (int p = 0; p < P; p++) {
                float base = b0[p] > 30.f ? b0[p] : 30.f, q0 = 25.f * q[3 * p] / base, q1 = q[3 * p + 1] - b1[p], q2 = q[3 * p + 2] - b2[p];
                float d0 = (q0 - km[3 * p]) * ks[3 * p], d1 = (q1 - km[3 * p + 1]) * ks[3 * p + 1], d2 = (q2 - km[3 * p + 2]) * ks[3 * p + 2];
                float body = -.5f * (d0 * d0 + d1 * d1 + d2 * d2) + kn[p];                          /* a figure should be here */
                float dark = li[p] < shade ? li[p] : shade, light = li[p] * (1 - m[p]) + dark * m[p], sq = 2.8f + 2.2f * m[p] + 2.f * (1 - li[p]);
                float e0 = (q0 - 25.f * light) / sq, e1 = (q0 - 17.f) * (1.f / 6), c1 = q1 * (1.f / 2.2f), c2 = q2 * (1.f / 2.6f);
                float field = fadd(-.5f * e0 * e0 - flog(sq), -.5f * e1 * e1 - l6) - .5f * (c1 * c1 + c2 * c2) - lc;      /* the field, light or in shade */
                sum += kw[p] * fadd(kb[p] >= 0 ? body : field, -11.5f);                             /* -11.5: anything else (ball, hand, blur) */
                all += kw[p];
            }
            out[i] += sum / all / n;
        }
    }
}

/* How yellow is every point, 0 to 1? Compared with the empty field loc at the same place. m: 1 where it is more than 0.3 */
API void NAME(yellow)(int n, const uint8_t *lab, const float *loc, const uint8_t *mask, float *y, uint8_t *m)
{
    for (int i = 0; i < n; i++) {
        float l = loc[3 * i] > 30.f ? loc[3 * i] : 30.f;
        float a = (lab[3 * i + 2] - loc[3 * i + 2] - 7.f) * (1.f / 14), b = (13.f - lab[3 * i + 1] + loc[3 * i + 1]) * (1.f / 5), c = (lab[3 * i] / l - .35f) * 5.f;
        a = a < 0 ? 0 : a > 1 ? 1 : a;
        b = b < 0 ? 0 : b > 1 ? 1 : b;
        c = c < 0 ? 0 : c > 1 ? 1 : c;
        float v = a * b * c * (mask[i] ? 1.f : 0.f);
        y[i] = v;
        m[i] = v > .3f;
    }
}

/* A picture made s times smaller: the mean of s x s points (s up to 16) */
API void NAME(smaller)(const uint8_t *im, int64_t step, int w, int h, int s, uint8_t *out)
{
    const int half = s * s / 2, all = s * s;
    for (int y = 0; y < h; y++) {
        uint16_t row[3 * 4096];
        const int n = 3 * w * s;
        memset(row, 0, sizeof(uint16_t) * n);
        for (int j = 0; j < s; j++) {
            const uint8_t *q = im + (int64_t)(y * s + j) * step;
            for (int x = 0; x < n; x++)
                row[x] += q[x];
        }
        for (int x = 0; x < w; x++) {
            int a = half, b = half, c = half;
            const uint16_t *q = row + 3 * x * s;
            for (int j = 0; j < s; j++) {
                a += q[3 * j];
                b += q[3 * j + 1];
                c += q[3 * j + 2];
            }
            out[3 * (y * w + x)] = a / all;
            out[3 * (y * w + x) + 1] = b / all;
            out[3 * (y * w + x) + 2] = c / all;
        }
    }
}
