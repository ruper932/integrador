import textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from collections import Counter
from datos import A, DIM
from stats import rows, dims

for f in ('Arial.TTF', 'Arialbd.TTF'):
    fm.fontManager.addfont('/usr/share/fonts/TTF/' + f)
plt.rcParams.update({'font.family': 'Arial', 'font.size': 9, 'axes.edgecolor': '#555555', 'axes.linewidth': 0.6,
                     'xtick.color': '#333333', 'ytick.color': '#333333', 'text.color': '#000000'})
CM = 1 / 2.54
# Divergente: dos polos (rojo = desacuerdo, azul = acuerdo) y gris neutro en el centro.
COL = ['#c8302f', '#f19c9b', '#cfcfcf', '#8fbbee', '#1f6fc8']
ETQ = ['1 Totalmente en\ndesacuerdo', '2 En desacuerdo', '3 Ni de acuerdo ni\nen desacuerdo', '4 De acuerdo', '5 Totalmente\nde acuerdo']
TXT = {1: 'El agua del ojo de agua comunitario alcanza para el riego de los invernaderos durante todo el año.',
 2: 'Las prácticas agrícolas se desarrollan sin reprogramarse por falta de agua.',
 3: 'La institución conoce con anticipación los periodos de escasez de agua.',
 4: 'El riego de los invernaderos se planifica con datos medidos y no solo con la experiencia.',
 5: 'La institución registra de forma continua variables del clima, como la temperatura, la humedad o el viento.',
 6: 'Se conoce cuánta agua puede captar un atrapanieblas en un día.',
 7: 'Los repuestos y los mantenimientos de los equipos se registran de forma ordenada.',
 8: 'Contar con una fuente complementaria de agua beneficiaría a las prácticas formativas.',
 9: 'Un histórico de mediciones ayudaría a evaluar la captación antes de invertir en más atrapanieblas.',
 10: 'Sería útil recibir un aviso cuando una estación deje de enviar datos.',
 11: 'Registrar los mantenimientos y los repuestos utilizados ayudaría a evitar interrupciones en la medición.',
 12: 'Me siento capaz de consultar información en un sistema web desde una computadora de la institución.',
 13: 'Un panel con indicadores y gráficos facilitaría entender el comportamiento del agua captada.',
 14: 'Exportar reportes en PDF o Excel sería útil para mi trabajo.',
 15: 'Es importante que el sistema funcione en la red local aunque no haya conexión a Internet.',
 16: 'El acceso con usuario y rol, y el registro de las operaciones, dan confianza en la información.',
 17: 'Una estimación del volumen de agua del día siguiente ayudaría a planificar el riego.',
 18: 'Confiaría más en la estimación si se muestra junto con el volumen real registrado.',
 19: 'Utilizaría la estimación como apoyo y no como única base para decidir el riego.',
 20: 'Es preferible que el sistema indique «sin datos suficientes» antes que mostrar una estimación poco confiable.'}


def likert(d, out):
    its = list(DIM[d])[::-1]
    fig, ax = plt.subplots(figsize=(16 * CM, (1.05 * len(its) + 2.2) * CM * 1.0 + 1.2))
    for y, i in enumerate(its):
        p = [100 * f / rows[i]['n'] for f in rows[i]['f']]
        left = -(p[0] + p[1] + p[2] / 2)
        for k in range(5):
            if p[k]:
                ax.barh(y, p[k], left=left, color=COL[k], height=0.62, edgecolor='white', linewidth=1)
                if p[k] >= 9:
                    ax.text(left + p[k] / 2, y, f'{p[k]:.0f} %', ha='center', va='center', fontsize=8,
                            color='white' if k in (0, 4) else '#000000')
                left += p[k]
    ax.set_yticks(range(len(its)))
    ax.set_yticklabels([f'{i}. ' + textwrap.fill(TXT[i], 46) for i in its], fontsize=8)
    ax.axvline(0, color='#555555', linewidth=0.6, zorder=0)
    ax.set_xlim(-100, 100)
    ax.set_xticks(range(-100, 101, 25))
    ax.set_xticklabels([f'{abs(v)} %' for v in range(-100, 101, 25)])
    ax.xaxis.grid(True, color='#e6e6e6', linewidth=0.5); ax.set_axisbelow(True)
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.set_xlabel('Porcentaje de encuestados (n = 11)', fontsize=8)
    ax.text(-50, len(its) - 0.45, '← Desacuerdo', ha='center', fontsize=8, color='#555555')
    ax.text(50, len(its) - 0.45, 'Acuerdo →', ha='center', fontsize=8, color='#555555')
    ax.set_ylim(-0.6, len(its) - 0.2)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in COL], labels=ETQ, loc='upper center',
               ncol=5, fontsize=7.5, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.86 if len(its) < 6 else 0.9))
    fig.savefig(out, dpi=300); plt.close(fig)


def perfil(out):
    preg = [('A1. Cargo', 1, ['Director', 'Docente', 'Personal administrativo', 'Personal de mantenimiento', 'Otro (técnico de campo)']),
            ('A2. Años en la institución', 2, ['Menos de 1', '1 a 5', '6 a 10', 'Más de 10']),
            ('A3. Participación en actividades de riego', 3, ['Nunca', 'Ocasionalmente', 'Semanalmente', 'Diariamente']),
            ('A4. Equipo que utiliza habitualmente', 4, ['Computadora', 'Teléfono celular', 'Ambos', 'Ninguno'])]
    fig, axs = plt.subplots(2, 2, figsize=(16 * CM, 10.5 * CM))
    for ax, (tit, j, ops) in zip(axs.flat, preg):
        c = Counter(a[j] for a in A)
        v = [c[o] for o in ops][::-1]
        ax.barh(range(len(ops)), v, color='#1f6fc8', height=0.6)
        for y, n in enumerate(v):
            ax.text(n + 0.1, y, f'{n} ({100 * n / 11:.0f} %)', va='center', fontsize=7.5)
        ax.set_yticks(range(len(ops))); ax.set_yticklabels([textwrap.fill(o, 16) for o in ops[::-1]], fontsize=7.5)
        ax.set_xlim(0, 7.5); ax.set_xticks(range(0, 8)); ax.tick_params(labelsize=7.5)
        ax.set_title(tit, fontsize=8.5, loc='left', fontweight='bold')
        ax.xaxis.grid(True, color='#e6e6e6', linewidth=0.5); ax.set_axisbelow(True)
        for s in ('top', 'right'):
            ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(out, dpi=300); plt.close(fig)


def medias(out):
    nom = {'D1': 'D1. Situación actual de la gestión\ndel agua y de la información', 'D2': 'D2. Necesidad de información',
           'D3': 'D3. Aceptación del sistema web', 'D4': 'D4. Predicción del volumen captado'}
    ds = ['D4', 'D3', 'D2', 'D1']
    fig, ax = plt.subplots(figsize=(16 * CM, 6.5 * CM))
    for x0, x1, t in [(1, 1.8, 'Muy bajo'), (1.81, 2.6, 'Bajo'), (2.61, 3.4, 'Medio'), (3.41, 4.2, 'Alto'), (4.21, 5, 'Muy alto')]:
        ax.text((x0 + x1) / 2, 3.62, t, ha='center', fontsize=7.5, color='#555555')
        ax.axvline(x1 + 0.005, color='#d0d0d0', linewidth=0.6) if x1 < 5 else None
    for y, d in enumerate(ds):
        m, sd = dims[d]['m'], dims[d]['sd']
        ax.plot([max(1, m - sd), min(5, m + sd)], [y, y], color='#555555', linewidth=1.2)
        ax.plot(m, y, 'o', color='#1f6fc8', markersize=8, markeredgecolor='white', markeredgewidth=1.5)
        ax.text(m, y + 0.24, f'{m:.2f}'.replace('.', ','), ha='center', fontsize=8)
    ax.set_yticks(range(4)); ax.set_yticklabels([nom[d] for d in ds], fontsize=8)
    ax.set_xlim(1, 5); ax.set_ylim(-0.5, 3.9); ax.set_xticks([1, 2, 3, 4, 5])
    ax.set_xlabel('Media de la dimensión (punto) ± desviación estándar (línea); escala de 1 a 5', fontsize=8)
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    fig.tight_layout(); fig.savefig(out, dpi=300); plt.close(fig)


if __name__ == '__main__':
    perfil('fig_perfil.png')
    for d in DIM:
        likert(d, f'fig_{d}.png')
    medias('fig_medias.png')
