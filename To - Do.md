# To-Do — Informe (PDF) y presentación

Guía para armar los dos entregables que faltan documentar. El **código** ya está en este repo; el **.zip** solo debe incluir copia del código + el PDF + la presentación.

---

## 1. Documento con evidencias (PDF)

**Objetivo del documento:** que otra persona pueda **replicar** el sistema y entender **por qué** diseñaron el modelo así y **por qué** usaron Neo4j.

No hace falta que sea largo: texto claro + buenas capturas/fotos.

### Estructura sugerida

#### Portada
- Título del proyecto, curso, nombres del equipo.

#### A. Evidencia del rompecabezas (fotos)
- Foto del puzzle **armado** con números y flechas (negra al norte, de color en conexiones).
- Breve descripción: cuántas piezas, si usa tablero, si hay más de un fragmento desconectado.

#### B. Justificación del **modelo de datos** (con diagrama)
Incluir un diagrama que muestre:
- `Puzzle` (datos del rompecabezas completo).
- `Piece` (cada pieza: número, color, borde, faltante, etc.).
- Relación `BELONGS_TO` (pieza → puzzle).
- Relación `CONNECTS_TO` entre piezas (color de flecha, lados, cola/hueco).

Explicar en pocas líneas:
- El puzzle es un **grafo**: piezas = nodos, encajes = aristas.
- `missing` en la pieza para el armado parcial.
- Cada pieza guarda **su propio lado** de la conexión (no se sobrescribe al editar el vecino).

**Captura Neo4j** del grafo con los nodos mostrando el **número** de pieza.

#### C. Justificación de la **tecnología** (Neo4j)
Comparar brevemente con **una alternativa** (PostgreSQL o MongoDB):
- Por qué un grafo encaja mejor que tablas o documentos para “siguiente pieza vecina”.
- Ventaja para BFS / armado desde cualquier pieza inicial.
- Mencionar que Neo4j Browser ayuda a validar el modelo en clase.

Una tabla corta o ½ página basta.

#### D. Cómo **replicar** la solución (paso a paso)
Numerar los pasos con capturas:

1. Requisitos: Docker, Python 3.11+.
2. `docker compose up -d` (Neo4j).
3. Entorno Python: `venv`, `pip install -r requirements.txt`, `.env` desde `.env.example`.
4. `uvicorn app.main:app --reload`.
5. `http://localhost:8000/` → crear rompecabezas.
6. Registrar todas las piezas (`/register?puzzle=...`).
7. Demo del profesor (`/demo?puzzle=...`).

Copiar o resumir desde el `README.md` del repo; las capturas son lo importante.

#### E. Evidencia del **programa** funcionando
Capturas de pantalla:

| Qué capturar | Para qué sirve |
|--------------|----------------|
| Formulario nuevo rompecabezas | Registro del puzzle |
| Registro de una pieza con conexiones | Modelo en uso |
| Pantalla “todas las piezas registradas” | Registro completo |
| Demo: pieza inicial (flecha negra al norte) | Algoritmo — inicio |
| Demo: paso de unir dos piezas | Algoritmo — BFS |
| Demo: marcar faltante + replan | Piezas faltantes |
| Demo: paso con hueco (si aplica en su puzzle) | Puente vía pieza faltante |
| Neo4j Browser con nodos y relaciones | Implementación en BD |

#### F. Algoritmo (texto + 1 figura)
- **Entrada:** id del puzzle, pieza inicial (cualquiera), piezas ya en la mesa (si replanifican), piezas marcadas faltantes.
- **Salida:** lista de pasos en español para el profesor.
- **Idea:** BFS por `CONNECTS_TO` omitiendo `missing`; si solo se llega a una pieza pasando por una faltante, instrucción de **colocación con hueco** (posición relativa, ej. “hacia suroeste de la pieza 5”).
- Opcional: diagrama de flujo simple (5 cajas).

#### G. Cierre breve
- 1 párrafo: qué lograron y limitaciones conocidas.

### Checklist de capturas (marcar al armar el PDF)

- [ ] Fotos del puzzle físico etiquetado
- [ ] Diagrama del modelo
- [ ] Justificación Neo4j (texto o tabla)
- [ ] Pasos de instalación/ejecución con capturas
- [ ] Demo sin piezas faltantes
- [ ] Demo con al menos una pieza faltante
- [ ] Neo4j Browser

**Exportar:** Word / Google Docs → PDF, o diseño directo en PDF. Imágenes nítidas.

---

## 2. Código fuente

Ya está en este repositorio. Para el .zip:

- Copiar la carpeta del proyecto **sin** `.venv`.
- Incluir `requirements.txt`, `.env.example`, `README.md`.
- **No** incluir `.env` con contraseña real.

No hace falta otro documento sobre el código; el informe solo debe decir “código en carpeta `03_Codigo`” o similar.

---

## 3. Presentación (exposición en clase)

**Meta:** explicar modelo + Neo4j + **demostración en vivo** del armado. Ensayar para no pasarse del tiempo que indique el docente.

### Diapositivas sugeridas (pocas, con imágenes)

1. Título y equipo  
2. Rompecabezas (foto) + convención de flechas  
3. Dos momentos: registro (armado) vs demo (desarmado)  
4. Diagrama del modelo (mismo del informe)  
5. Por qué Neo4j (3 bullets)  
6. Arquitectura: navegador → FastAPI → Neo4j  
7. Cómo funciona el algoritmo (BFS, faltantes, hueco) — 1 slide  
8. **“Demostración”** (slide casi vacío; el resto es en vivo)  
9. Conclusiones  

### Demo en vivo (lo más importante para la nota)

**Antes:** Neo4j y `uvicorn` corriendo; puzzle **ya registrado** en la BD; puzzle físico **desarmado**.

1. Abrir `/demo?puzzle=<id>`.  
2. Elegir pieza inicial (ej. 5) → **Iniciar demo**.  
3. Leer 2–3 pasos en voz alta; compañero arma con las piezas físicas.  
4. **Marcar una pieza faltante** → replanificar → mostrar que “En la mesa” no se pierde lo ya armado.  
5. Si sale un paso de **hueco**, explicarlo en una frase.

**Respaldo:** capturas o video corto por si falla la laptop.

### Reparto oral sugerido

- Una persona: modelo + Neo4j (slides).  
- Otra: demo (teclado + “profesor” con piezas).  
- Todos ensayan el guion una vez con cronómetro.

---

## 4. Orden sugerido de trabajo

1. Terminar registro del puzzle en la app y Neo4j.  
2. Tomar **todas las capturas y fotos** (lista de arriba).  
3. Armar **PDF** (compañero del informe).  
4. Armar **presentación** con las mismas imágenes.  
5. Ensayar demo + empaquetar .zip (PDF + PPTX + código).

---

*Solo informe y presentación; requisitos de entrega y rúbrica están en el enunciado del curso.*
