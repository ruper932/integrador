"""Respuestas del cuestionario (Anexo 1) tal como las entregó el usuario el 2026-12-14."""
A = [  # ID, cargo, años, riego, equipo
 ('P01','Director','Más de 10','Ocasionalmente','Ambos'),
 ('P02','Docente','6 a 10','Semanalmente','Ambos'),
 ('P03','Docente','1 a 5','Diariamente','Ambos'),
 ('P04','Docente','Más de 10','Semanalmente','Computadora'),
 ('P05','Docente','1 a 5','Semanalmente','Teléfono celular'),
 ('P06','Docente','Menos de 1','Ocasionalmente','Ambos'),
 ('P07','Personal administrativo','6 a 10','Nunca','Computadora'),
 ('P08','Personal administrativo','1 a 5','Nunca','Ambos'),
 ('P09','Personal de mantenimiento','6 a 10','Diariamente','Teléfono celular'),
 ('P10','Personal de mantenimiento','1 a 5','Diariamente','Teléfono celular'),
 ('P11','Otro (técnico de campo)','1 a 5','Diariamente','Ambos'),
]
B = {'P01':'22221225555555555545','P02':'12111125544555545555','P03':'11211125554554545554',
     'P04':'22222134544445554555','P05':'11111125444454545454','P06':'22211125554555444545',
     'P07':'33222234545545554445','P08':'32322234445555454444','P09':'11111115455343545555',
     'P10':'11211125455443544554','P11':'11111115555555555555'}
DIM = {'D1': range(1, 8), 'D2': range(8, 12), 'D3': range(12, 17), 'D4': range(17, 21)}
R = {p: [int(c) for c in v] for p, v in B.items()}
assert all(len(v) == 20 for v in R.values()) and len(R) == 11
