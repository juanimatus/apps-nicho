# Agente de clases (instrucciones para Claude Code)

Esta carpeta convierte grabaciones de clases de la UAI en fuentes de NotebookLM, un cuaderno por materia.

Cuando Juani diga "procesá las clases", "subí las clases nuevas" o algo parecido:
1. Corré `python agente.py --probar`. Si algo dice FALTA, explicale en criollo qué paso de GUIA.md le falta y pará.
2. Corré `python agente.py` y mostrale el resumen: qué clases se procesaron y en qué cuaderno quedaron.
3. Si NotebookLM falla, corré `python agente.py --solo-md` y decile que suba a mano los .md de `Transcripciones/<Materia>/`.

Cuando pregunte "¿qué dijo el profe de X?": buscá primero en `Transcripciones/` (grep) y respondé citando el archivo y la marca [hh:mm:ss]. Para respuestas más elaboradas, recomendale preguntar en el cuaderno de NotebookLM de esa materia.

Nunca subas `.env`, `client_secret.json` ni `token.json` a GitHub ni los muestres en pantalla.
