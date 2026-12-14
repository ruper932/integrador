from statistics import mean, stdev, variance
from datos import R, DIM, A
from collections import Counter
P = sorted(R)
def item(i): return [R[p][i-1] for p in P]
rows = {}
for i in range(1, 21):
    x = item(i); f = Counter(x)
    rows[i] = dict(f=[f[k] for k in range(1,6)], n=len(x), m=mean(x), sd=stdev(x), ac=100*(f[4]+f[5])/len(x))
dims = {}
for d, its in DIM.items():
    allx = [v for i in its for v in item(i)]; f = Counter(allx)
    pers = [mean(R[p][i-1] for i in its) for p in P]
    tot = [sum(R[p][i-1] for i in its) for p in P]
    k = len(its); alpha = k/(k-1)*(1 - sum(variance(item(i)) for i in its)/variance(tot))
    dims[d] = dict(f=[f[k] for k in range(1,6)], n=len(allx), m=mean(pers), sd=stdev(pers), ac=100*(f[4]+f[5])/len(allx), alpha=alpha)
if __name__ == '__main__':
    for i, r in rows.items(): print(i, r['f'], f"{r['m']:.2f} {r['sd']:.2f} {r['ac']:.1f}")
    for d, r in dims.items(): print(d, r['f'], r['n'], f"{r['m']:.2f} {r['sd']:.2f} {r['ac']:.1f} alfa={r['alpha']:.3f}")
    for j, name in enumerate(['cargo','años','riego','equipo'], 1): print(name, Counter(a[j] for a in A))
