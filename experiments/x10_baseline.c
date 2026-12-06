/* X10 native baseline: gcc -O2, same algorithms as the URF0 descriptors. Reads one case file, prints results and best-of-5 kernel time. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static int *ri(int n) { return (int *)malloc(sizeof(int) * (n > 0 ? n : 1)); }
static double *rd(int n) { return (double *)malloc(sizeof(double) * (n > 0 ? n : 1)); }

/* kind 1 BFS, 3 closure with conflict test: reach over CSR (edge i->j for j in row i); loop to fixpoint */
static void reach(int n, const int *rp, const int *cl, int *v) {
    int changed = 1; int *nv = ri(n);
    while (changed) {
        changed = 0; memcpy(nv, v, sizeof(int) * n);
        for (int i = 0; i < n; i++) if (v[i]) for (int k = rp[i]; k < rp[i + 1]; k++) nv[cl[k]] = 1;
        for (int i = 0; i < n; i++) if (nv[i] != v[i]) changed = 1;
        memcpy(v, nv, sizeof(int) * n);
    }
    free(nv);
}
int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r"); int kind; if (fscanf(f, "%d", &kind) != 1) return 2;
    double best = 1e9, t0; int reps = 5;
    if (kind == 1 || kind == 3) {
        int n, m; fscanf(f, "%d %d", &n, &m); int *rp = ri(n + 1), *cl = ri(m), *v0 = ri(n), *v = ri(n);
        for (int i = 0; i <= n; i++) fscanf(f, "%d", &rp[i]); for (int i = 0; i < m; i++) fscanf(f, "%d", &cl[i]); for (int i = 0; i < n; i++) fscanf(f, "%d", &v0[i]);
        int conflict = 0, undecided = 0;
        for (int r = 0; r < reps; r++) {
            memcpy(v, v0, sizeof(int) * n); t0 = now(); reach(n, rp, cl, v);
            if (kind == 3) { int h = n / 2; conflict = 0; undecided = 0; for (int i = 0; i < h; i++) { if (v[i] && v[h + i]) conflict = 1; if (!v[i] && !v[h + i]) undecided++; } }
            double t = now() - t0; if (t < best) best = t;
        }
        for (int i = 0; i < n; i++) printf("%d\n", v[i]);
        if (kind == 3) printf("%d\n%d\n", conflict, undecided);
    } else if (kind == 2) {
        int n; fscanf(f, "%d", &n); unsigned *A = (unsigned *)malloc(sizeof(unsigned) * n * n), *P = (unsigned *)malloc(sizeof(unsigned) * n * n); unsigned long long tri = 0;
        for (int i = 0; i < n * n; i++) fscanf(f, "%u", &A[i]);
        for (int r = 0; r < reps; r++) {
            t0 = now(); memset(P, 0, sizeof(unsigned) * n * n);
            for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) { unsigned s = 0; for (int k = 0; k < n; k++) s += A[i * n + k] * A[k * n + j]; P[i * n + j] = s; }
            tri = 0; for (int i = 0; i < n * n; i++) tri += (unsigned)(A[i] * P[i]);
            double t = now() - t0; if (t < best) best = t;
        }
        printf("%llu\n", tri);
    } else if (kind == 5 || kind == 14) {
        int n, m, steps; double k, dt, c; fscanf(f, "%d %d %d", &n, &m, &steps);
        int *rp = ri(n + 1), *cl = ri(m); double *x0 = rd(n), *v0 = rd(n), *x = rd(n), *v = rd(n), *fo = rd(n), *e = rd(n), *y = rd(n);
        for (int i = 0; i <= n; i++) fscanf(f, "%d", &rp[i]); for (int i = 0; i < m; i++) fscanf(f, "%d", &cl[i]);
        if (kind == 5) { fscanf(f, "%lf %lf", &k, &dt); for (int i = 0; i < n; i++) fscanf(f, "%lf", &x0[i]); for (int i = 0; i < n; i++) fscanf(f, "%lf", &v0[i]); }
        else { fscanf(f, "%lf", &c); for (int i = 0; i < n; i++) fscanf(f, "%lf", &e[i]); for (int i = 0; i < n; i++) fscanf(f, "%lf", &x0[i]); }
        for (int r = 0; r < reps; r++) {
            memcpy(x, x0, sizeof(double) * n); if (kind == 5) memcpy(v, v0, sizeof(double) * n); t0 = now();
            for (int s = 0; s < steps; s++) {
                if (kind == 5) {
                    for (int i = 0; i < n; i++) { double a = 0; for (int q = rp[i]; q < rp[i + 1]; q++) a += k * (x[cl[q]] - x[i]); fo[i] = a; }
                    for (int i = 0; i < n; i++) v[i] = v[i] + dt * fo[i]; for (int i = 0; i < n; i++) x[i] = x[i] + dt * v[i];
                } else {
                    for (int i = 0; i < n; i++) { double a = 0; for (int q = rp[i]; q < rp[i + 1]; q++) a += c * x[cl[q]]; y[i] = e[i] * x[i] + a; }
                    memcpy(x, y, sizeof(double) * n);
                }
            }
            double t = now() - t0; if (t < best) best = t;
        }
        for (int i = 0; i < n; i++) printf("%.17g\n", x[i]);
    } else if (kind == 18) {
        int N, steps; double c; fscanf(f, "%d %d %lf", &N, &steps, &c); double *E0 = rd(N), *H0 = rd(N), *E = rd(N), *H = rd(N);
        for (int i = 0; i < N; i++) fscanf(f, "%lf", &E0[i]); for (int i = 0; i < N; i++) fscanf(f, "%lf", &H0[i]);
        for (int r = 0; r < reps; r++) {
            memcpy(E, E0, sizeof(double) * N); memcpy(H, H0, sizeof(double) * N); t0 = now();
            for (int s = 0; s < steps; s++) {
                for (int i = 0; i < N - 1; i++) H[i] = H[i] + c * (E[i + 1] - E[i]);
                for (int i = 1; i < N; i++) E[i] = E[i] + c * (H[i] - H[i - 1]);
            }
            double t = now() - t0; if (t < best) best = t;
        }
        for (int i = 0; i < N; i++) printf("%.17g\n", E[i]);
    } else return 2;
    printf("TIME_S %.9g\n", best);
    return 0;
}
