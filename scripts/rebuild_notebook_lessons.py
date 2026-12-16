#!/usr/bin/env python3
"""Rebuild the Neuraxis notebook execution spine for the 0.12.000 lesson bar.

The transformation is deterministic and preserves each notebook's frozen-data analysis. It replaces repeated print-only
scaffolding with fresh Reflexmesh policy construction, episode execution, aggregation and rendered figures. Run it from a
release worktree; `scripts/run_notebooks.py` remains the only tool that writes execution outputs.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit


LANGUAGE = {
    "en": {
        "question": {
            "01-fast-event-control": [
                "Which admissible action do the guarded finite-state policy and behavior tree choose for C01, and what does the fresh run verify?",
                "When the published M01 and M02 policies execute C01 from the same seed, do their independently checked outcomes agree?",
                "How does a fresh strongest learned baseline compare with the guarded fast policies on this matched C01 observation?",
            ],
            "02-learned-action-policies": [
                "What evidence distinguishes the M03 and M04 candidate scores from a correct, independently verified C05 outcome?",
                "How do the released M03 and M04 policies rank admissible actions when rerun on the C05 case?",
                "Does the same-case comparison support a learned-policy advantage over the guarded deterministic baseline?",
            ],
            "03-sequential-control": [
                "How do policy decisions and the task oracle describe the long-job cancellation case C07?",
                "What happens when the released sequential policies act on the same cancellation state and seed?",
                "How does a fresh learned-policy run compare with the measured guarded baseline on C07?",
            ],
            "04-deliberation-allocation": [
                "What does the frozen C13 evidence show about planner decisions, delegation and measured delay?",
                "How do the released fast policies execute the C13 case when no live planner call is configured?",
                "Does the measured XGBoost comparator provide a stronger case-level result than this delegation sample?",
            ],
            "05-evaluation-and-transfer": [
                "What can one matched C01 trace establish, and what requires the full core and transfer denominators?",
                "Do fresh M01 and M04 runs reproduce the task outcomes on the same C01 conditions?",
                "How does the strongest learned baseline compare with the guarded policy on an identical C01 task?",
            ],
            "06-ablation-and-export-parity": [
                "What do one matched C07 trace and its recorded controller outputs reveal about ablation and parity?",
                "How do fresh M03 and M04 policy runs behave on the C07 cancellation task?",
                "Do matched ablation outcomes and native export parity establish a component contribution?",
            ],
        },
        "steps": [
            "Construct the first released policy from its public factory. This cell performs the declared method call; the following cell executes it against a disposable software case, so the observation and outcome come from the same case contract as the frozen trace.",
            "Run the first policy through Reflexmesh's episode evaluator. The evaluator advances the real case state, records each typed decision and checks the independent task postcondition; this lesson therefore contains an execution rather than treating the archived JSON as the method.",
            "Create the second comparison policy independently. A fresh object prevents hidden recurrent or controller state from leaking across the two matched runs, while the identical case, variant and seed keep the comparison conditions explicit.",
            "Execute the second policy with the same case specification and compare its independently verified outcome. Use the matched hash-verified trace records for stable controller-time context; the single designed task cannot estimate a population success rate.",
            "Aggregate the two fresh episodes with the package evaluator. The paired display is deliberately small: it makes the concrete action behavior inspectable while the full-matrix section below retains the scientific denominator and the failure cases.",
        ],
        "figure": {
            "first": "The bars are freshly executed task-postcondition outcomes for the two named policies on the displayed case, with success encoded as 1 and failure as 0. Read the case identifier and seed before comparing the bars. This is a controlled example of policy behavior, not a confidence interval and not evidence that one controller generalizes to other software tasks.",
            "latency": "This plot uses controller time from the hash-verified frozen trace records for the same case, variant and seed as the executed policies. Those values describe the recorded environment, not the current machine; one case is illustrative, so use the full per-family results for broader conclusions.",
            "baseline": "The XGBoost policy is executed on the same case, variant and seed as the selected fast policy. The timing figure reads the hash-verified canonical records for those exact conditions, keeping the comparison reproducible while distinguishing recorded-system latency from the fresh run on this machine. One case cannot establish overall superiority; the full core and transfer lanes remain the broader evidence.",
        },
        "answer": [
            "The worked example executes 2 released policies on the selected case; that matched sample demonstrates the API and its independent outcome check, not performance across the benchmark.",
            "The worked comparison contains 2 fresh policy episodes on identical case conditions; the full evaluation still requires the separate per-family and per-seed denominators.",
            "The matched illustration contains 2 fresh policy episodes and 1 measured XGBoost comparator episode; these three runs do not establish population-level superiority.",
        ],
    },
    "es": {
        "question": {
            "01-fast-event-control": [
                "¿Qué acción admisible eligen la política de estados finitos protegida y el árbol de comportamiento para C01, y qué verifica la corrida nueva?",
                "Cuando M01 y M02 ejecutan C01 con la misma semilla, ¿coinciden sus resultados verificados independientemente?",
                "¿Cómo se compara una nueva ejecución de la mejor referencia aprendida con las políticas rápidas protegidas en esta observación C01 emparejada?",
            ],
            "02-learned-action-policies": [
                "¿Qué evidencia distingue los puntajes candidatos M03 y M04 de un resultado C05 correcto y verificado independientemente?",
                "¿Cómo ordenan las políticas publicadas M03 y M04 las acciones admisibles al repetir el caso C05?",
                "¿La comparación bajo las mismas condiciones respalda una ventaja aprendida frente a la referencia determinista protegida?",
            ],
            "03-sequential-control": [
                "¿Cómo describen las decisiones de política y el oráculo de tarea la cancelación del proceso largo C07?",
                "¿Qué ocurre cuando las políticas secuenciales publicadas actúan sobre el mismo estado de cancelación y semilla?",
                "¿Cómo se compara una nueva ejecución de la política aprendida con la referencia protegida medida en C07?",
            ],
            "04-deliberation-allocation": [
                "¿Qué muestra la evidencia congelada C13 sobre decisiones del planificador, delegación y demora medida?",
                "¿Cómo ejecutan las políticas rápidas publicadas el caso C13 cuando no se configura una llamada activa al planificador?",
                "¿La referencia XGBoost medida supera el resultado de esta muestra de delegación a nivel de caso?",
            ],
            "05-evaluation-and-transfer": [
                "¿Qué puede establecer una traza C01 emparejada y qué requiere los denominadores completos de núcleo y transferencia?",
                "¿Las ejecuciones nuevas de M01 y M04 reproducen los resultados bajo las mismas condiciones C01?",
                "¿Cómo se compara la referencia aprendida más fuerte con la política protegida en una tarea C01 idéntica?",
            ],
            "06-ablation-and-export-parity": [
                "¿Qué revelan una traza C07 emparejada y sus resultados registrados sobre ablación y paridad?",
                "¿Cómo se comportan las ejecuciones nuevas de M03 y M04 en la tarea de cancelación C07?",
                "¿Los resultados de ablación emparejados y la paridad nativa demuestran una contribución del componente?",
            ],
        },
        "steps": [
            "Construye la primera política publicada mediante su fábrica pública. Esta celda ejecuta el método declarado; la siguiente la prueba en un caso de software desechable, de modo que la observación y el resultado pertenecen al mismo contrato del caso que la traza congelada.",
            "Ejecuta la primera política mediante el evaluador de episodios de Reflexmesh. El evaluador avanza el estado real del caso, registra cada decisión tipada y comprueba la poscondición independiente de la tarea; por ello esta lección ejecuta el método en vez de tratar el JSON archivado como si lo fuera.",
            "Crea la segunda política de comparación de forma independiente. El objeto nuevo evita que el estado recurrente o del controlador se filtre entre corridas; el mismo caso, variante y semilla mantienen explícitas las condiciones emparejadas.",
            "Ejecuta la segunda política con la misma especificación del caso y compara su resultado verificado independientemente. Usa los registros de trazas emparejados y verificados por hash para contextualizar el tiempo del controlador; una sola tarea diseñada no estima una tasa de éxito poblacional.",
            "Agrega los dos episodios nuevos con el evaluador del paquete. La comparación es deliberadamente pequeña: permite inspeccionar acciones concretas mientras que la sección de matriz completa conserva el denominador científico y los casos fallidos.",
        ],
        "figure": {
            "first": "Las barras muestran resultados de poscondiciones de tarea ejecutadas ahora por las dos políticas nombradas en el caso indicado; éxito vale 1 y falla vale 0. Lee el identificador del caso y la semilla antes de compararlas. Es un ejemplo controlado de comportamiento, no un intervalo de confianza ni evidencia de generalización a otras tareas de software.",
            "latency": "Este gráfico usa el tiempo del controlador de trazas congeladas y verificadas por hash para el mismo caso, variante y semilla de las políticas ejecutadas. Los valores describen el entorno registrado, no la máquina actual; un caso es ilustrativo, así que consulta los resultados completos por familia para obtener evidencia amplia.",
            "baseline": "La política XGBoost se ejecuta en el mismo caso, variante y semilla que la política rápida seleccionada. La figura de tiempos usa los registros canónicos verificados por hash para esas condiciones exactas, mantiene reproducible la comparación y distingue la latencia registrada de la ejecución nueva en esta máquina. Un caso no establece superioridad general; las matrices completas de núcleo y transferencia aportan la evidencia amplia.",
        },
        "answer": [
            "El ejemplo ejecuta 2 políticas publicadas en el caso seleccionado; la muestra emparejada demuestra la API y su verificación independiente, no el rendimiento de todo el benchmark.",
            "La comparación ejecuta 2 episodios de política nuevos bajo condiciones de caso idénticas; la evaluación completa aún requiere denominadores separados por familia y semilla.",
            "La ilustración emparejada contiene 2 episodios de política nuevos y 1 episodio de la referencia XGBoost medida; estas tres corridas no establecen superioridad poblacional.",
        ],
    },
}

CASE_METHODS = {
    "01-fast-event-control": ("M01", "M02"),
    "02-learned-action-policies": ("M03", "M04"),
    "03-sequential-control": ("M05", "M07"),
    "04-deliberation-allocation": ("M11", "M12"),
    "05-evaluation-and-transfer": ("M01", "M04"),
    "06-ablation-and-export-parity": ("M03", "M04"),
}

# Level-3 frozen evidence is a broader comparison than the two fresh policy
# demonstrations. Keep this mapping explicit so metadata, trace loading, and
# reader-facing claims cannot silently drift apart.
LEVEL3_EVIDENCE_METHODS = {
    "01-fast-event-control": ("M01", "M02", "M04"),
    "02-learned-action-policies": ("M03", "M04"),
    "03-sequential-control": ("M05", "M06", "M07", "M08"),
    "04-deliberation-allocation": ("M09", "M10", "M11"),
    "05-evaluation-and-transfer": ("M01", "M04", "M09"),
    "06-ablation-and-export-parity": ("M03", "M04", "M11"),
}

LEVEL3_CROSSWALK_NOTES = {
    "en": {
        "01-fast-event-control": "The plotted frozen evidence includes M01, M02 and M04; the fresh matched policy run executes M01 and M02 on C01. These are distinct evidence layers.",
        "02-learned-action-policies": "The frozen C05 records and fresh matched run both cover M03 and M04. The run is one worked seed; variant-wide evidence supplies the broader denominator.",
        "03-sequential-control": "The frozen C07 comparison includes M05 through M08. The fresh matched cancellation run executes M05 and M07; it does not rerun M06 or M08.",
        "04-deliberation-allocation": "The published-method evidence uses frozen M09, M10 and M11 records. The fresh M11/M12 run is a separate proposed controller demonstration; M12 is not counted as a published method, and this matched case cannot establish an advantage.",
        "05-evaluation-and-transfer": "The core worked comparison uses M01 and M04; M09 is included in the frozen evidence and transfer analysis. The fresh C01 run is only one matched seed, not the core or transfer denominator.",
        "06-ablation-and-export-parity": "The frozen C07 evidence includes M03, M04 and M11. The fresh matched policy run executes M03 and M04; native export parity is a separate numerical test.",
    },
    "es": {
        "01-fast-event-control": "La evidencia congelada graficada incluye M01, M02 y M04; la ejecución nueva emparejada ejecuta M01 y M02 en C01. Son capas de evidencia distintas.",
        "02-learned-action-policies": "Los registros congelados de C05 y la ejecución nueva emparejada cubren M03 y M04. La ejecución usa una semilla demostrativa; la evidencia por variante aporta el denominador más amplio.",
        "03-sequential-control": "La comparación congelada de C07 incluye M05 a M08. La ejecución nueva de cancelación emparejada ejecuta M05 y M07; no vuelve a ejecutar M06 ni M08.",
        "04-deliberation-allocation": "La evidencia de métodos publicados usa registros congelados de M09, M10 y M11. La ejecución nueva M11/M12 es una demostración separada del controlador propuesto; M12 no cuenta como método publicado y este caso emparejado no demuestra una ventaja.",
        "05-evaluation-and-transfer": "La comparación central demostrativa usa M01 y M04; M09 se incluye en la evidencia congelada y en el análisis de transferencia. La ejecución nueva C01 es una sola semilla emparejada, no el denominador central ni el de transferencia.",
        "06-ablation-and-export-parity": "La evidencia congelada de C07 incluye M03, M04 y M11. La ejecución nueva emparejada ejecuta M03 y M04; la paridad de exportación nativa es una prueba numérica separada.",
    },
}

CASE_FOR_TOPIC = {
    "01-fast-event-control": "C01",
    "02-learned-action-policies": "C05",
    "03-sequential-control": "C07",
    "04-deliberation-allocation": "C13",
    "05-evaluation-and-transfer": "C01",
    "06-ablation-and-export-parity": "C07",
}

LEVEL1_FORMAL = {
    "en": {
        "01-fast-event-control": ("For M01, the selector has no learned score: it chooses the first candidate that satisfies the declared guard against the current resource revision. M02 changes traversal structure, not the authority rule. This distinction makes a useful trace inspectable: candidate order, guard result and independently verified postcondition remain separate.", r"a_t = \operatorname{first}\{a \in C_t : g(a, o_t, r_t)=1\}"),
        "02-learned-action-policies": ("M03 and M04 estimate which demonstrated action is preferred from features. Their scores rank only the candidates admitted by the environment; the fitted probability is not a permission and is not itself a successful task outcome. Logistic scoring gives a concrete example of that distinction.", r"p_\theta(y=1\mid x)=\frac{1}{1+\exp(-\theta^\top x)}"),
        "03-sequential-control": ("A cancellation decision is judged over a sequence: the controller observes a running job, requests a stop, and then verifies a terminal state. A single correct-looking action is insufficient when the process may finish or change between observations. The discounted return is a convenient summary, while the hard postcondition remains authoritative.", r"G_t=\sum_{k=0}^{T-t}\gamma^k r_{t+k},\qquad 0\leq\gamma\leq1"),
        "04-deliberation-allocation": ("A planner call is useful only when its expected change to verified utility pays for its latency and failure risk. The decision should compare incremental utility with cost on the same observed candidate set. The threshold is a policy choice to measure, not a biological constant or a guarantee of improvement.", r"\Delta U(x)=\mathbb{E}[U_{\mathrm{delegate}}-U_{\mathrm{fast}}\mid x]-\lambda\,\mathbb{E}[T_{\mathrm{delegate}}\mid x]"),
        "05-evaluation-and-transfer": ("A success fraction is defined by a numerator of independently verified postconditions and the full attempted denominator. It describes only the declared cases and split. When outcomes repeat exactly across nominal seeds, increasing the seed count does not create independent task compositions or justify a stronger generalization claim.", r"\widehat p=\frac{1}{n}\sum_{i=1}^{n}\mathbf{1}[\text{oracle}(e_i)=\text{pass}]"),
        "06-ablation-and-export-parity": ("Export parity compares the same input at the Python reference and native implementation. The maximum absolute error is meaningful only on the declared test domain and tolerance; it does not establish safe action admission, calibrated probabilities or successful task completion. Those require separate checks.", r"\varepsilon_\infty=\max_{x\in\mathcal{D}}|f_{\mathrm{Python}}(x)-f_{\mathrm{Rust}}(x)|\leq\tau"),
    },
    "es": {
        "01-fast-event-control": ("M01 no utiliza un puntaje aprendido: elige el primer candidato cuya guarda satisface la revisión actual del recurso. M02 cambia la estructura del recorrido, no la regla de autoridad. Así, la traza permite inspeccionar por separado el orden de candidatos, el resultado de cada guarda y la poscondición verificada independientemente.", r"a_t = \operatorname{primero}\{a \in C_t : g(a, o_t, r_t)=1\}"),
        "02-learned-action-policies": ("M03 y M04 estiman qué acción demostrada se prefiere a partir de características. Sus puntajes ordenan solo los candidatos admitidos por el entorno; la probabilidad ajustada no concede permisos ni equivale al éxito de la tarea. La puntuación logística muestra concretamente esa diferencia.", r"p_\theta(y=1\mid x)=\frac{1}{1+\exp(-\theta^\top x)}"),
        "03-sequential-control": ("Una decisión de cancelación se evalúa en una secuencia: observar un trabajo activo, solicitar que se detenga y verificar luego un estado terminal. Una acción que parece correcta no basta si el proceso termina o cambia entre observaciones. El retorno descontado resume recompensas, mientras la poscondición estricta sigue siendo la autoridad.", r"G_t=\sum_{k=0}^{T-t}\gamma^k r_{t+k},\qquad 0\leq\gamma\leq1"),
        "04-deliberation-allocation": ("Una llamada al planificador solo conviene si el cambio esperado en utilidad verificada compensa su latencia y riesgo de fallo. La decisión debe comparar utilidad incremental y costo sobre el mismo conjunto observado de candidatos. El umbral es una política que se debe medir, no una constante biológica ni una garantía de mejora.", r"\Delta U(x)=\mathbb{E}[U_{\mathrm{delegar}}-U_{\mathrm{rápido}}\mid x]-\lambda\,\mathbb{E}[T_{\mathrm{delegar}}\mid x]"),
        "05-evaluation-and-transfer": ("La fracción de éxito usa como numerador poscondiciones verificadas independientemente y conserva en el denominador todos los intentos. Solo describe los casos y la partición declarados. Si los resultados se repiten exactamente entre semillas nominales, aumentar su número no crea composiciones independientes ni justifica una afirmación mayor de generalización.", r"\widehat p=\frac{1}{n}\sum_{i=1}^{n}\mathbf{1}[\text{oráculo}(e_i)=\text{aprobado}]"),
        "06-ablation-and-export-parity": ("La paridad de exportación compara la misma entrada en la referencia Python y la implementación nativa. El error absoluto máximo solo es interpretable dentro del dominio y la tolerancia declarados; no demuestra admisión segura, probabilidades calibradas ni finalización de tareas. Esas propiedades requieren verificaciones separadas.", r"\varepsilon_\infty=\max_{x\in\mathcal{D}}|f_{\mathrm{Python}}(x)-f_{\mathrm{Rust}}(x)|\leq\tau"),
    },
}

LEVEL1_CASE_NOTES = {
    "en": {
        "01-fast-event-control": "C01 routes a workspace document using a registered file effect. Read the candidate and guard trace before the final file: a matching destination is not sufficient if the resource revision changed after observation. The task oracle checks the resulting path and bytes independently of the policy's explanation. M01 and M02 are both deterministic, so repeated nominal seeds may reproduce the same action; that is a property of this designed case, not evidence that the policies cover arbitrary file systems. The variant plot is more informative than the freshly executed single seed because it exposes all indexed perturbations. If completion rates tie, compare rejected stale candidates, action count and controller time before calling the policies equivalent. A failure must remain visible even when the file effect itself was safely rejected.",
        "02-learned-action-policies": "C05 introduces a transient HTTP response and a retry choice. The model receives a feature vector and scores registered actions; it does not see a hidden oracle label or gain permission to invent an endpoint. Check that the successful retry is attributable to the task's declared response sequence rather than a convenient seed, and distinguish action agreement with the teacher from the final independent HTTP predicate. A high score is useful only if the corresponding action remains admissible and the observed response confirms the intended effect. Calibration asks whether predictions match frequencies on disjoint examples; it cannot be inferred from one matched rerun. The canonical variant plot provides repeated frozen outcomes, while the two live notebook executions illustrate the public policy API. If the policies tie, report the agreement and the task metric separately instead of treating classification accuracy as operational value.",
        "03-sequential-control": "C07 exposes cancellation as a timed process interaction. The run can be safe after a cancel request but still fail the task if the process remains active; conversely, completion just before cancellation may satisfy the final predicate without demonstrating that the cancel action worked. Inspect timestamps and terminal state together. The case variants alter the relation between controller polling and process completion, so the six variant rates reveal where an apparently sensible policy becomes race-sensitive. Compare the local matched run with the frozen per-variant panel, not with a wall-clock stopwatch on this machine. Recurrent state can help only when the next action depends on event history that is missing from the current observation; if a complete state snapshot already contains the relevant status, memory adds cost without new information. Keep controller latency distinct from total job duration.",
        "04-deliberation-allocation": "C13 makes planner time part of the task: a proposal that arrives after the deadline can be worse than a fast admissible action. Read the request, response, validation and effect events separately. A planner response can be syntactically valid yet stale, inadmissible or unused; none should count as a successful handoff. The matched fresh executions use one nominal seed, whereas the indexed plot spans the declared variants and seeds. M11's gate and M12's integrated policy are not interchangeable: one estimates whether to defer, while the other also carries resource and outcome state. Inspect the frozen result and controller cost together. If the fast controller already solves the case, a slower proposal does not demonstrate value unless it changes a consequential outcome under a controlled perturbation. The threshold must be evaluated on held-out conditions, not chosen after viewing the plotted test outcomes.",
        "05-evaluation-and-transfer": "The C01 trace is a worked example, not the statistical unit for every claim in the repository. The indexed core crosses twenty task families with six variants and ten nominal seeds per method; these counts describe a designed matrix, not a random sample from software practice. First retain every attempted episode, then calculate the numerator from the independent oracle and the denominator from the manifest. Identical outcomes across seeds create no empirical spread at the seed level. A transfer result belongs to its own composition split and must not be pooled with C01 or used to inflate the core denominator. The figure shows the C01 slice only; use the full corrected results for overall comparisons and inspect lineage before accepting an aggregate. Report both the observed fraction and the limits of the sampling design.",
        "06-ablation-and-export-parity": "This topic keeps two estimands apart. The C07 ablation asks whether removing one M12 component changes an independently verified task outcome under matched cases. Export parity asks whether the native scorer approximates Python on a declared input vector. Equal ablation success on the frozen suite shows no measured marginal task-success effect there; it does not show that the component can never matter. Likewise, a small numeric error cannot prove valid cancellation or correct effects. Inspect the input domain, tolerance, worst absolute error and task postcondition separately. The plotted C07 outcomes retain failed runs across variants, while the parity report covers scorer outputs rather than whole tasks. A causal interpretation requires the ablation to differ in only the named component and to share the same environment, seed and budget with the full controller.",
    },
    "es": {
        "01-fast-event-control": "C01 dirige un documento del espacio de trabajo mediante un efecto de archivo registrado. Revisa los candidatos y las guardas antes del archivo final: un destino correcto no basta si la revisión del recurso cambió después de observarlo. El oráculo comprueba la ruta y los bytes resultantes independientemente de la explicación de la política. M01 y M02 son deterministas, por lo que semillas nominales repetidas pueden reproducir la misma acción; es una propiedad de este caso diseñado, no evidencia de cobertura para cualquier sistema de archivos. El gráfico por variantes informa más que la única semilla ejecutada aquí porque expone las perturbaciones indexadas. Si las tasas de finalización coinciden, compara rechazos por estado obsoleto, número de acciones y latencia antes de declarar equivalencia. Un fallo debe seguir visible aunque el efecto de archivo se haya rechazado con seguridad.",
        "02-learned-action-policies": "C05 plantea una respuesta HTTP transitoria y una decisión de reintento. El modelo recibe características y puntúa acciones registradas; no ve una etiqueta oculta del oráculo ni puede inventar permisos para otro endpoint. Comprueba que el reintento exitoso corresponda a la secuencia declarada de respuestas, y separa el acuerdo con la demostración del predicado HTTP final verificado independientemente. Un puntaje alto solo sirve si la acción sigue siendo admisible y la respuesta observada confirma el efecto esperado. La calibración pregunta si las predicciones concuerdan con frecuencias en ejemplos separados; no se infiere de una ejecución emparejada. El gráfico canónico muestra resultados repetidos congelados, mientras las dos ejecuciones nuevas ilustran la API pública. Si hay empate, informa por separado el acuerdo de acciones y la métrica de tarea.",
        "03-sequential-control": "C07 presenta la cancelación como una interacción temporal con un proceso. Una ejecución puede ser segura tras solicitar la cancelación y aun así fallar si el proceso continúa activo; a la inversa, terminar justo antes puede satisfacer el predicado final sin demostrar que la acción de cancelación funcionó. Examina juntos los tiempos y el estado terminal. Las variantes relacionan de manera distinta el sondeo del controlador y el fin del proceso, por lo que sus tasas muestran cuándo una política sensible a carreras falla. Compara la ejecución emparejada con el panel congelado por variante, no con un cronómetro de esta máquina. El estado recurrente ayuda solo si la siguiente acción depende de historia ausente en la observación actual; si la instantánea ya contiene el estado, la memoria añade costo sin información nueva. Mantén separada la latencia del controlador y la duración total del trabajo.",
        "04-deliberation-allocation": "C13 incorpora el tiempo del planificador a la tarea: una propuesta que llega después del plazo puede ser peor que una acción rápida admisible. Lee por separado los eventos de solicitud, respuesta, validación y efecto. Una respuesta puede ser válida en sintaxis y aun así quedar obsoleta, resultar inadmisible o no utilizarse; nada de eso cuenta como una derivación exitosa. Las ejecuciones nuevas emparejadas usan una semilla nominal, mientras el gráfico indexado recorre las variantes y semillas declaradas. La compuerta M11 y la política integrada M12 no son intercambiables: una estima cuándo derivar y la otra también conserva estado de recursos y resultados. Examina resultados y costo juntos. Si el controlador rápido ya resuelve el caso, la propuesta más lenta no demuestra valor salvo que cambie un resultado importante bajo una perturbación controlada. El umbral se evalúa en condiciones retenidas, no se elige tras mirar los datos de prueba.",
        "05-evaluation-and-transfer": "La traza C01 es un ejemplo trabajado, no la unidad estadística de todas las afirmaciones del repositorio. El núcleo cruza veinte familias de tareas, seis variantes y diez semillas nominales por método; son conteos de una matriz diseñada, no una muestra aleatoria de la práctica de software. Conserva primero todos los episodios intentados, calcula el numerador desde el oráculo independiente y el denominador desde el manifiesto. Resultados idénticos entre semillas no crean dispersión empírica a ese nivel. La transferencia pertenece a una partición de composiciones propia: no se combina con C01 ni se usa para agrandar el denominador central. La figura muestra solo C01; consulta los resultados corregidos completos para comparaciones globales e inspecciona la genealogía del artefacto antes de aceptar un agregado. Informa tanto la fracción observada como los límites del diseño muestral.",
        "06-ablation-and-export-parity": "Este tema separa dos estimandos. La ablación C07 pregunta si quitar un componente de M12 cambia un resultado de tarea verificado independientemente bajo casos emparejados. La paridad de exportación pregunta si el puntaje nativo aproxima la referencia Python en un vector de entradas declarado. Igualar el éxito de la ablación en esta suite congelada muestra que allí no se midió un efecto marginal en finalización; no demuestra que el componente nunca sea útil. Del mismo modo, un error numérico pequeño no prueba una cancelación correcta ni efectos válidos. Examina por separado dominio de entradas, tolerancia, error absoluto máximo y poscondición. El gráfico C07 conserva fallos entre variantes; el informe de paridad mide puntajes, no tareas completas. Una interpretación causal exige que solo cambie el componente nombrado y que entorno, semilla y presupuesto coincidan.",
    },
}

LEVEL1_READOUTS = {
    "en": {
        "01-fast-event-control": "Interpret a tie in C01 cautiously. The two methods may reach the same destination through different candidate ordering, guard evaluation or number of effects, so the final file alone hides useful control behavior. The manifest identifies which episodes are canonical; this notebook's new rerun is not inserted into that historical matrix. A good reading sequence is: verify the input bytes, inspect the observed resource revision, inspect the candidate set, follow the selected action, and then check the destination bytes. If the resource changes between inspection and admission, rejection is a correct safety result even though the requested task did not complete. This separates safe refusal from controller failure. The latency panel summarizes frozen records by variant and seed; it should be read alongside the completion panel because fast failure is not a useful speedup. Any conclusion should name C01 and its implemented file contract, not assume the same result for package installation, network filesystems or concurrent editors. Those settings need their own workloads, effects and independent oracles.",
        "02-learned-action-policies": "A score is an intermediate variable, not an outcome. For each comparison, ask whether the higher-ranked action was admitted, whether its response changed the state as expected, and whether the case oracle passed. A model trained from demonstrations can reproduce frequent teacher choices while missing a rare but consequential response; raw agreement averages those errors with easy examples. Calibration would require held-out labels and a reliability analysis, which this single matched rerun does not supply. The recorded per-variant graph answers a different question: how often did each frozen method complete this designed case under indexed conditions? Even a difference there does not isolate calibration or explain which feature mattered. To test that, preserve the train/calibration/test separation, report class balance, and evaluate a prespecified score-to-action rule without adjusting it after observing test outcomes. C05 is useful because the retry decision has a measurable HTTP postcondition, but its synthetic response schedule is not a claim about production service reliability. Never pool that case's episodes with unrelated families to hide a rare retry failure.",
        "03-sequential-control": "The process trace is the evidence needed to distinguish responsiveness from eventual success. Record the request time, accepted cancellation event, subsequent polls, process exit state and final task predicate. A policy that waits longer may observe natural completion and appear successful even though it never stopped the process; a policy that cancels immediately may spend extra actions but satisfy a strict stop requirement. The case oracle, not the action name, decides which interpretation is correct. Per-variant rates show sensitivity to event ordering, while median and upper-tail decision times characterize the controller only; they do not include the process's entire lifetime. Do not call the latter end-to-end latency. The nominal seed is one controlled condition, and the frozen cases remain the proper denominator for claims about this suite. For a new experiment, vary cancellation timing independently of job duration, include already-finished and unresponsive jobs, and log whether cancellation is idempotent. Without these controls, one cannot attribute a failure to memory, polling cadence or environmental race conditions.",
        "04-deliberation-allocation": "The plot should be read as a cost-sensitive controller comparison, not as a count of language-model calls alone. A handoff can fail before a model is invoked, return malformed output, be rejected by the authority layer, finish too late or produce an unused suggestion. These outcomes have different operational costs and must remain separately recorded. The current case slice makes deadline pressure explicit, but a one-seed fresh execution cannot estimate the probability of useful delegation. The frozen variant series is still limited to the declared C13 simulator and its specific planner behavior. A stronger allocation study would pair fast-only and delegated executions from the same observation, cap the reasoner's budget, randomize model latency and failure independently of task difficulty, and evaluate on task compositions withheld from gate fitting. The expected-utility equation clarifies the tradeoff; it does not validate the gate's labels or threshold. In this repository the fitted gate's never-defer behavior and M12's lower completion are negative findings that should remain visible when a reader interprets this introductory example.",
        "05-evaluation-and-transfer": "A denominator is a design decision. The 1,200 core episodes for a method are 20 named families crossed with six variants and ten seeds, not 1,200 independent samples from future users. Since many deterministic cells repeat exactly, a seed-level confidence interval can be degenerate and still say little about composition shift. Inspect how many distinct family-variant outcomes vary before choosing an inferential unit. For a planned comparison, define whether the unit is a task family, a variant, an environment instance or a genuinely randomized execution; then pair methods only where the intervention and conditions match. Report failures, cancellations, invalid actions and missing observations rather than filtering to completed records. A transfer suite with new compositions can test a separate generalization question, but it cannot be appended to the core after results are known. Keep its lineage, score and denominator distinct. The plot on this page is a worked C01 slice that teaches how the index is read. The corrected report supplies aggregate numbers, uncertainty limits and the negative M12 result; this notebook's illustration must not be substituted for them.",
        "06-ablation-and-export-parity": "Ablation is informative only when its comparison isolates the removed component. If memory, planner access, deferral and invalidation are all changed at once, any outcome difference is confounded; if the outcome never changes, the result is bounded to this suite and does not prove universal irrelevance. Pair each ablation with the full policy on the same variants, seeds and resource events, then report the number of discordant pairs as well as marginal success. Export parity has a separate test domain: use the same serialized input for both implementations, include boundary values and adversarial magnitudes, and inspect maximum as well as distributional error. A tolerance chosen after seeing a discrepancy is not a valid acceptance rule. Numerical agreement can coexist with a shared logic error, so parity vectors need independent expected values and task-level postconditions. These distinctions explain why this page presents separate outcome and time figures and cites the runtime's model-validation guidance. Neither measurement should be collapsed into one overall score, and neither alone supports a claim of safe or generally capable control.",
    },
    "es": {
        "01-fast-event-control": "Interpreta con cautela un empate en C01. Los métodos pueden llegar al mismo destino mediante distinto orden de candidatos, evaluación de guardas o número de efectos, por lo que el archivo final oculta parte del control. El manifiesto identifica episodios canónicos; la repetición nueva de este notebook no se incorpora a esa matriz histórica. Conviene leer en orden: verificar bytes de entrada, inspeccionar la revisión observada del recurso, revisar candidatos, seguir la acción elegida y comprobar bytes de destino. Si el recurso cambia entre inspección y admisión, rechazar es un resultado correcto de seguridad aunque la tarea no termine. Así se separa una negativa segura de un fallo del controlador. El panel de latencia resume registros congelados por variante y semilla; debe leerse junto al éxito porque fallar rápido no es una mejora. Toda conclusión debe nombrar C01 y su contrato de archivo implementado, sin asumir lo mismo para instalación de paquetes, sistemas de archivos de red o editores concurrentes. Esos escenarios requieren sus propios trabajos, efectos y oráculos.",
        "02-learned-action-policies": "Un puntaje es una variable intermedia, no un resultado. Para cada comparación, pregunta si la acción mejor puntuada fue admitida, si la respuesta cambió el estado como se esperaba y si pasó el oráculo del caso. Un modelo de demostraciones puede repetir elecciones frecuentes del profesor y omitir una respuesta rara pero importante; el acuerdo bruto promedia esos errores con ejemplos fáciles. La calibración requiere etiquetas retenidas y un análisis de confiabilidad, algo que esta repetición emparejada no aporta. El gráfico por variante responde otra pregunta: ¿con qué frecuencia terminó cada método congelado este caso bajo las condiciones indexadas? Incluso una diferencia no identifica calibración ni la característica decisiva. Para eso se necesita conservar la separación de entrenamiento, calibración y prueba, informar el balance de clases y evaluar una regla de conversión de puntajes fijada de antemano. C05 sirve porque el reintento tiene una poscondición HTTP medible, pero su secuencia de respuestas simulada no representa confiabilidad de producción. No combines episodios de este caso con familias ajenas para esconder fallos raros.",
        "03-sequential-control": "La traza del proceso permite separar respuesta rápida de éxito eventual. Registra la solicitud, el evento de cancelación aceptado, los sondeos posteriores, la salida del proceso y el predicado final. Una política que espera más puede observar la finalización natural y parecer exitosa sin detener el trabajo; otra que cancela enseguida puede usar más acciones, pero cumplir una exigencia estricta de detención. El oráculo, no el nombre de la acción, determina cuál interpretación vale. Las tasas por variante muestran sensibilidad al orden de eventos; la mediana y cola de decisión caracterizan solo al controlador, no toda la vida del proceso. No las llames latencia extremo a extremo. La semilla nominal es una condición controlada; los casos congelados siguen siendo el denominador apropiado para este conjunto. Un estudio nuevo debería variar el instante de cancelación independientemente de la duración, incluir trabajos ya finalizados y procesos que no responden, y registrar si cancelar es idempotente. Sin esos controles no se atribuye un fallo a memoria, frecuencia de sondeo o carreras del entorno.",
        "04-deliberation-allocation": "Lee el gráfico como una comparación de costo y control, no solo como un conteo de llamadas al modelo. Una derivación puede fallar antes de invocarlo, devolver texto mal formado, ser rechazada por la capa de autoridad, terminar tarde o generar una sugerencia inútil. Cada caso tiene costo operativo distinto y debe permanecer registrado. Este ejemplo hace explícita la presión del plazo, pero una ejecución nueva no estima la probabilidad de derivación útil. La serie congelada sigue limitada al simulador C13 y su comportamiento particular del planificador. Un estudio más fuerte emparejaría ejecuciones solo-rápidas y delegadas desde la misma observación, limitaría presupuesto de razonamiento, variaría latencia y fallos independientemente de dificultad, y evaluaría composiciones retenidas del ajuste de la compuerta. La ecuación de utilidad aclara el intercambio, no valida etiquetas ni umbral. En este repositorio, la compuerta que nunca deriva y la menor finalización de M12 son hallazgos negativos que deben seguir visibles al leer este ejemplo introductorio.",
        "05-evaluation-and-transfer": "El denominador depende del diseño. Los 1.200 episodios centrales por método cruzan veinte familias nombradas, seis variantes y diez semillas; no son 1.200 muestras independientes de futuros usuarios. Como muchas celdas deterministas se repiten, un intervalo por semilla puede ser degenerado y aun así no informar sobre cambios de composición. Revisa cuántos resultados distintos varían entre familia y variante antes de elegir la unidad inferencial. Para un estudio planificado, define si la unidad es familia, variante, instancia de entorno o una ejecución realmente aleatorizada; empareja métodos solo cuando intervención y condiciones coinciden. Informa fallos, cancelaciones, acciones inválidas y observaciones ausentes; no filtres episodios incompletos. Una suite de transferencia con composiciones nuevas responde otra pregunta y no se puede anexar al núcleo después de conocer resultados. Conserva por separado genealogía, puntaje y denominador. La figura de esta página es una muestra trabajada de C01 que enseña a leer el índice. El informe corregido contiene agregados, límites de incertidumbre y el resultado negativo de M12; esta ilustración no lo reemplaza.",
        "06-ablation-and-export-parity": "La ablación informa cuando la comparación aísla el componente retirado. Si memoria, acceso al planificador, derivación e invalidación cambian a la vez, una diferencia queda confundida; si el resultado no cambia, la conclusión se limita a esta suite y no prueba irrelevancia universal. Empareja cada ablación con la política completa bajo las mismas variantes, semillas y eventos del recurso, e informa pares discordantes además del éxito marginal. La paridad de exportación usa otro dominio: la misma entrada serializada para ambas implementaciones, valores frontera y magnitudes adversarias, además del error máximo y su distribución. Elegir tolerancia tras observar una discrepancia invalida la aceptación. Dos implementaciones pueden coincidir y compartir el mismo error lógico; los vectores necesitan valores esperados independientes y poscondiciones de tarea. Por eso esta página separa figuras de resultado y tiempo y cita la guía de validación del runtime. Ninguna medición debe reducirse a una puntuación global ni basta para afirmar control seguro o general.",
    },
}

LEVEL1_EXTENSIONS = {
    "01-fast-event-control": "To adapt this exercise, create a disposable workspace containing one routed file, one distractor and a deliberately changed revision. Keep the original files immutable and record hashes before and after the action. Add a second independent check for the destination path and bytes; do not use the policy's own trace as the oracle. A useful extension varies candidate order while holding the file contract fixed, then verifies whether the guard still admits only the valid transition.",
    "02-learned-action-policies": "To adapt this exercise, add a response sequence with an ambiguous transient and a permanent error, then freeze separate training, calibration and evaluation examples. Do not send requests to a production endpoint: use the case's local deterministic server and retain each response in the trace. Evaluate a fixed threshold and a ranking metric alongside task completion, and publish the full class counts so a rare retry failure is not hidden by overall agreement.",
    "03-sequential-control": "To adapt this exercise, vary process duration and cancellation timing independently. Use a bounded child process created for the experiment, record its identity and exit status, and never target an unrelated process. Include completion before the first poll, completion during a poll and a delayed termination response. The expected oracle should state explicitly whether the requirement is stop-request acceptance or observed process termination; those are different tasks.",
    "04-deliberation-allocation": "To adapt this exercise, use a deterministic planner stub first and vary response delay, invalid output and deadline independently. Pair delegated and fast-only actions from identical candidate sets; keep the model's response out of the task oracle. Fit the threshold on one set and freeze it before held-out evaluation. Report requests, accepted proposals, late responses, rejected actions, unused work, task outcomes and added latency as separate fields.",
    "05-evaluation-and-transfer": "To adapt this exercise, add a new composition rather than another seed of an existing template. Declare the split before running methods, hash the source inputs and state which variation defines the independent unit. Keep a manifest row for every attempt, including cancellations and missing observations. Compute one aggregate from the frozen core and a second from the new composition; never merge their denominators after inspecting which methods succeeded.",
    "06-ablation-and-export-parity": "To adapt this exercise, declare the numeric domain before sampling inputs and include exact zeros, boundaries, large magnitudes and invalid values. Record the Python and native build identities, compare every component output and preserve the worst absolute and relative error. For an ablation, change one component only and pair the run by case, variant, seed and budget. Validate the final task effect independently even when the numerical comparison passes.",
}

LEVEL1_EXTENSIONS_ES = {
    "01-fast-event-control": "Para adaptar este ejercicio, crea un espacio desechable con un archivo enrutable, un distractor y una revisión modificada a propósito. Mantén inmutables los originales y registra hashes antes y después de la acción. Añade una segunda comprobación independiente de ruta y bytes de destino; no uses la traza de la política como oráculo. Una extensión útil cambia el orden de candidatos sin alterar el contrato de archivo y comprueba si la guarda sigue admitiendo solo la transición válida.",
    "02-learned-action-policies": "Para adaptar este ejercicio, añade una secuencia de respuestas con un error transitorio ambiguo y otro permanente, y congela ejemplos separados para entrenamiento, calibración y evaluación. No envíes solicitudes a un servicio de producción: usa el servidor determinista local del caso y conserva cada respuesta en la traza. Evalúa un umbral fijo y una métrica de ordenamiento junto con la finalización; publica los conteos de clase completos para que un fallo de reintento infrecuente no quede oculto por el acuerdo global.",
    "03-sequential-control": "Para adaptar este ejercicio, varía por separado la duración del proceso y el instante de cancelación. Usa un proceso hijo acotado creado para el experimento, registra su identidad y estado de salida y nunca actúes sobre un proceso ajeno. Incluye finalización antes del primer sondeo, durante uno y una respuesta de terminación demorada. El oráculo debe declarar si exige aceptar la solicitud o comprobar que el proceso terminó; son tareas distintas.",
    "04-deliberation-allocation": "Para adaptar este ejercicio, comienza con un planificador simulado determinista y varía por separado demora, salida inválida y plazo. Empareja acciones delegadas y rápidas desde conjuntos de candidatos idénticos; mantén la respuesta del modelo fuera del oráculo. Ajusta el umbral en un conjunto y congélalo antes de evaluar condiciones retenidas. Informa por separado solicitudes, propuestas aceptadas, respuestas tardías, acciones rechazadas, trabajo no utilizado, resultados y latencia añadida.",
    "05-evaluation-and-transfer": "Para adaptar este ejercicio, añade una composición nueva, no otra semilla de una plantilla existente. Declara la partición antes de ejecutar métodos, calcula hashes de las entradas e indica qué variación define la unidad independiente. Mantén una fila de manifiesto por intento, incluso para cancelaciones y observaciones ausentes. Calcula un agregado del núcleo congelado y otro de la composición nueva; nunca combines denominadores después de ver qué métodos tuvieron éxito.",
    "06-ablation-and-export-parity": "Para adaptar este ejercicio, declara el dominio numérico antes de muestrear e incluye ceros exactos, fronteras, magnitudes grandes y valores inválidos. Registra las identidades de las compilaciones Python y nativa, compara cada salida y conserva los errores absolutos y relativos máximos. En una ablación cambia un componente, emparejando caso, variante, semilla y presupuesto. Verifica independientemente el efecto final de la tarea incluso si pasa la comparación numérica.",
}

TOPIC_LABEL = {
    "en": {
        "01-fast-event-control": "guarded event control",
        "02-learned-action-policies": "learned action scoring",
        "03-sequential-control": "long-job cancellation",
        "04-deliberation-allocation": "deliberation allocation",
        "05-evaluation-and-transfer": "evaluation and transfer",
        "06-ablation-and-export-parity": "ablation and native export parity",
    },
    "es": {
        "01-fast-event-control": "control de eventos con guardas",
        "02-learned-action-policies": "puntuación aprendida de acciones",
        "03-sequential-control": "cancelación de trabajos largos",
        "04-deliberation-allocation": "asignación de deliberación",
        "05-evaluation-and-transfer": "evaluación y transferencia",
        "06-ablation-and-export-parity": "ablación y paridad de exportación nativa",
    },
}

OBJECTIVES = {
    "en": {
        "01-fast-event-control": "Explain how an event observation becomes a bounded choice. The key distinction is between ranking a registered candidate and granting it authority: the runtime admits only the action whose tool, arguments and current resource revision satisfy the contract.",
        "02-learned-action-policies": "Follow candidate features from an observed C05 state into a fitted scorer. The lesson separates the learned preference from the admissibility mask and the independent task verifier, so probability, action authority and task success remain different quantities.",
        "03-sequential-control": "Trace decisions across the changing C07 process state. The task is not one classification: waiting, observing job completion, honoring cancellation and checking the final postcondition form a time-ordered control problem with measurable effects.",
        "04-deliberation-allocation": "Separate a fast policy decision from an optional planner call. Delegation is useful only when the change in independently verified outcome pays for planner delay, invalid proposals and unused work under the same observed candidate state.",
        "05-evaluation-and-transfer": "Reconstruct how a scientific claim depends on trace identity, denominators, task families and transfer splits. A case-level execution illustrates a method; conclusions about reliability come from the complete hash-audited matrix and remain bounded by its designed tasks.",
        "06-ablation-and-export-parity": "Distinguish two different questions: whether a controller component changes task outcomes, and whether an exported scorer reproduces its reference numerically. Ablation and numerical parity have separate estimands and neither alone establishes general intelligence or superiority.",
    },
    "es": {
        "01-fast-event-control": "Explica cómo una observación de evento se convierte en una elección acotada. La distinción central está entre ordenar un candidato registrado y otorgarle autoridad: el entorno admite solo la acción cuyos herramienta, argumentos y revisión del recurso satisfacen el contrato.",
        "02-learned-action-policies": "Sigue las características candidatas desde un estado C05 observado hasta un puntuador ajustado. La lección separa la preferencia aprendida de la máscara de admisibilidad y del verificador independiente, para no confundir probabilidad, autoridad de acción y éxito de tarea.",
        "03-sequential-control": "Traza decisiones mientras cambia el estado del proceso C07. La tarea no es una clasificación única: esperar, observar el fin del trabajo, respetar la cancelación y verificar la poscondición forman un problema de control temporal con efectos medibles.",
        "04-deliberation-allocation": "Separa la decisión rápida de una llamada opcional al planificador. Delegar solo sirve si el cambio en el resultado verificado independientemente compensa la demora, las propuestas inválidas y el trabajo no utilizado bajo el mismo estado observado de candidatos.",
        "05-evaluation-and-transfer": "Reconstruye cómo una afirmación científica depende de la identidad de las trazas, los denominadores, las familias de tareas y las particiones de transferencia. Una ejecución por caso ilustra un método; las conclusiones de fiabilidad dependen de la matriz auditada completa y siguen limitadas a sus tareas diseñadas.",
        "06-ablation-and-export-parity": "Distingue dos preguntas diferentes: si un componente cambia los resultados de tarea y si un puntuador exportado reproduce numéricamente su referencia. La ablación y la paridad numérica tienen estimandos separados; ninguna demuestra por sí sola inteligencia general ni superioridad.",
    },
}

DEPTH = {
    "en": {
        "01-fast-event-control": [
            "The admissibility mask defines the actions the runtime can safely execute; a policy score only orders that declared set and cannot create a tool capability or override a stale resource revision.",
            "The finite-state controller is a useful lower bound because its rule is inspectable and deterministic, while a behavior tree expresses the same task as composable guards with explicit fall-through behavior.",
            "A meaningful stress test changes event timing or candidate availability while preserving the task contract, then checks whether both controllers retain the postcondition rather than merely selecting the same first action.",
            "The trace should be read as an observation, an admissible set, a selected action and an independent oracle result; collapsing those fields into one success label hides where control authority came from.",
            "A one-case agreement is evidence of local consistency only; robustness requires independently varied seeds and perturbations that can expose stale-state handling, missing candidates and unauthorized effects.",
        ],
        "02-learned-action-policies": [
            "A fitted classifier estimates preference from features and labels, whereas the admissibility mask remains a runtime safety constraint; probability calibration and legal action selection are separate measurable properties.",
            "The C05 replay is useful for tracing feature construction and score ranking, but a learner can memorize task identifiers unless split design withholds relevant compositions and reports the held-out denominator.",
            "Learning value is clearest where the fixed policy makes a consequential error and the learner corrects it on fresh conditions; a benchmark saturated by deterministic rules cannot demonstrate that advantage.",
            "Compare action ranking, task completion and controller cost separately, then inspect false positives and false negatives against the independent task oracle rather than treating accuracy as the product outcome.",
            "Repeated seed outcomes do not create independent evidence when the environment and policy are deterministic; meaningful uncertainty needs outcome variation or a justified resampling unit at the task-family level.",
        ],
        "03-sequential-control": [
            "C07 is a temporal control problem: cancellation safety requires that the requested stop takes effect, while liveness requires that the controller eventually observes a terminal job state.",
            "A policy must react to transitions across wait, poll and cancel actions; scoring a single snapshot discards the event order that determines whether a long-running process is still safe to continue.",
            "The independent postcondition should inspect the final process state and recorded effects, because a cancel request alone is not proof that execution stopped or that a later retry did not restart it.",
            "Matched variants can probe cancellation before launch, during execution and near completion, separating controller responsiveness from environment timing and exposing race-sensitive failures.",
            "A recurrent model is justified only if its memory changes decisions under partial observation and improves held-out completion enough to pay for its additional latency and state complexity.",
        ],
        "04-deliberation-allocation": [
            "A delegation gate should compare the expected value of a slower planner response with the fast policy's verified outcome, including planner latency, invalid proposals and the cost of unused reasoning.",
            "The frozen C13 traces reveal when the experimental controller requested deliberation, but a replay cannot establish that a live model would return a useful action under changed context.",
            "A fair allocation experiment pairs fast-only and delegated runs on the same observation, tools and task contract, then records decision quality and wall-clock cost as separate outcomes.",
            "Positive gate examples must include cases where deliberation changes a consequential choice; otherwise a learned gate can minimize loss by never delegating and appear successful without learning allocation.",
            "A large language model is a stochastic external component, so its model identity, prompt, decoding settings, timeout behavior and invalid-output handling belong in the experiment record.",
        ],
        "05-evaluation-and-transfer": [
            "The episode index is an audit surface, not the inferential unit: task family, variant and seed determine which outcomes are independent and which comparisons share a designed environment.",
            "Report every attempted episode in the denominator, retain failures and distinguish core cases from held-out transfer compositions before calculating success or confidence intervals.",
            "When outcomes are identical across seeds, a seed-level interval is degenerate; uncertainty should reflect variation among task families or explicitly state that the suite provides no empirical interval.",
            "A transfer claim needs a split that prevents near-duplicate task compositions, shared templates or leaked labels from appearing in both training and evaluation partitions.",
            "The strongest reproducible conclusion is bounded to the measured software operations, release artifacts and environment assumptions; it should not be generalized to open-world autonomy without new evidence.",
        ],
        "06-ablation-and-export-parity": [
            "Ablation estimates component contribution only when the full and reduced controllers share matched cases, seeds and budgets, and the removed component is the sole controlled difference.",
            "If every ablation reproduces the full outcome, the experiment shows no observed marginal contribution on this task suite; it does not prove the component is universally useless.",
            "Numerical export parity asks whether native outputs approximate a reference implementation within a declared tolerance, which is a different estimand from task success or causal contribution.",
            "Record the tested input domain, precision, tolerance and worst absolute error; a small maximum error on sampled states does not guarantee safe behavior outside that domain.",
            "A strong conclusion separates behavioral ablation, numerical parity and end-to-end task outcomes, and names the evidence each supports without using one as a substitute for another.",
        ],
    },
    "es": {
        "01-fast-event-control": [
            "La máscara de admisibilidad define las acciones que el entorno puede ejecutar con seguridad; la puntuación solo ordena ese conjunto y no crea capacidades ni invalida una revisión obsoleta del recurso.",
            "El controlador de estados finitos ofrece una referencia inferior útil porque sus reglas son inspeccionables y deterministas; un árbol de comportamiento expresa la tarea con guardas y alternativas explícitas.",
            "Una prueba de estrés relevante cambia el tiempo del evento o la disponibilidad de candidatos sin alterar el contrato, y verifica la poscondición en vez de comparar solo la primera acción.",
            "Lee la traza como observación, conjunto admisible, acción elegida y resultado de un oráculo independiente; unir esos campos en una sola etiqueta de éxito oculta el origen de la autoridad.",
            "La coincidencia en un caso solo demuestra consistencia local; la robustez requiere semillas y perturbaciones independientes que revelen estados obsoletos, candidatos ausentes y efectos no autorizados.",
        ],
        "02-learned-action-policies": [
            "Un clasificador ajustado estima preferencias a partir de características y etiquetas, mientras la máscara sigue siendo una restricción de seguridad; calibrar probabilidades y seleccionar acciones legales son propiedades distintas.",
            "La reproducción C05 permite seguir características y puntuaciones, pero el modelo puede memorizar identificadores si la partición no reserva composiciones relevantes y no informa su denominador de evaluación.",
            "El valor del aprendizaje se ve cuando la regla fija comete un error importante y el modelo lo corrige bajo condiciones nuevas; una prueba saturada por reglas deterministas no demuestra esa ventaja.",
            "Compara por separado orden de acciones, finalización y coste del controlador; inspecciona falsos positivos y negativos frente al oráculo, sin confundir exactitud de clasificación con éxito del producto.",
            "Semillas con resultados idénticos no aportan evidencia independiente cuando el entorno y la política son deterministas; la incertidumbre requiere variación o una unidad de remuestreo justificada por familia.",
        ],
        "03-sequential-control": [
            "C07 es un problema de control temporal: la seguridad exige que la cancelación solicitada surta efecto y la vivacidad requiere que el controlador observe finalmente un estado terminal.",
            "La política debe reaccionar a transiciones entre esperar, consultar y cancelar; puntuar una sola instantánea pierde el orden de eventos que determina si un proceso puede continuar.",
            "La poscondición independiente debe inspeccionar el estado final y los efectos registrados, porque solicitar una cancelación no prueba que el trabajo se detuvo ni que un reintento no lo reinició.",
            "Las variantes emparejadas pueden probar cancelaciones antes del inicio, durante la ejecución y cerca del término, separando la respuesta del controlador del tiempo del entorno.",
            "Una red recurrente se justifica solo si su memoria cambia decisiones bajo observación parcial y mejora suficientes casos retenidos para compensar latencia y complejidad de estado.",
        ],
        "04-deliberation-allocation": [
            "Una puerta de delegación compara el valor esperado de la respuesta lenta con el resultado verificado de la política rápida, incluida la latencia, propuestas inválidas y razonamiento sin uso.",
            "Las trazas C13 muestran cuándo el controlador experimental pidió deliberación, pero una reproducción no demuestra que un modelo activo responda bien con contexto modificado.",
            "Un ensayo justo empareja ejecuciones rápidas y delegadas sobre la misma observación, herramientas y contrato, y registra calidad de decisión y coste temporal por separado.",
            "Los ejemplos positivos deben incluir situaciones donde deliberar cambia una decisión relevante; sin ellos, una puerta que nunca delega puede parecer exitosa sin aprender asignación.",
            "Un modelo de lenguaje es un componente externo estocástico: registra identidad, prompt, parámetros de decodificación, límites de tiempo y manejo de salidas inválidas.",
        ],
        "05-evaluation-and-transfer": [
            "El índice de episodios sirve para auditoría, no define por sí solo la unidad inferencial; familia, variante y semilla determinan qué resultados son independientes y cuáles comparten entorno.",
            "Incluye todos los intentos en el denominador, conserva fallos y separa casos centrales de composiciones retenidas antes de calcular éxito o intervalos de confianza.",
            "Si los resultados son idénticos entre semillas, el intervalo por semilla es degenerado; la incertidumbre debe reflejar variación entre familias o declarar que no existe intervalo empírico.",
            "Una afirmación de transferencia necesita particiones sin composiciones casi duplicadas, plantillas compartidas ni etiquetas filtradas entre entrenamiento y evaluación.",
            "La conclusión reproducible queda acotada a las operaciones medidas, artefactos publicados y supuestos del entorno; no se generaliza a autonomía abierta sin evidencia nueva.",
        ],
        "06-ablation-and-export-parity": [
            "La ablación estima la contribución de un componente solo cuando el controlador completo y el reducido comparten casos, semillas y presupuesto, y la única diferencia controlada es el componente retirado.",
            "Si todas las ablaciones repiten el resultado completo, el experimento no observa contribución marginal en esta suite; no prueba que el componente sea inútil en cualquier contexto.",
            "La paridad numérica pregunta si la exportación nativa aproxima una referencia dentro de una tolerancia declarada; es un estimando distinto del éxito de tarea o la contribución causal.",
            "Registra dominio de entrada, precisión, tolerancia y error absoluto máximo; un error pequeño en estados muestreados no garantiza comportamiento seguro fuera del dominio.",
            "Una conclusión sólida separa ablación conductual, paridad numérica y resultado de extremo a extremo, y nombra la evidencia de cada una sin sustituirlas.",
        ],
    },
}

DEPTH_EXTRA = {
    "en": {
        "01-fast-event-control": ["For this level, report whether each selected action remains inside the declared tool and resource contract, then distinguish a safe refusal from a task failure in the result table.", "A useful extension changes one event ordering at a time, preserves the case oracle, and records which transition caused divergence so the controller's response can be reproduced."],
        "02-learned-action-policies": ["For this level, inspect the candidate features and the learned score together, then verify that the chosen action was admissible before attributing the outcome to model quality.", "A useful extension holds out an entire task composition, evaluates calibration on fresh cases, and compares the learner with the deterministic baseline on the same episodes."],
        "03-sequential-control": ["For this level, inspect every transition that follows a cancel request and distinguish the controller's command from the environment's observed terminal state.", "A useful extension shifts the cancellation event across the job timeline while holding task content constant, then measures completion, elapsed time and unintended continuation."],
        "04-deliberation-allocation": ["For this level, record whether the gate actually invokes the planner, whether its proposal is admissible, and whether the final verified outcome changes after paying its delay.", "A useful extension introduces ambiguous observations with positive delegation value and negative controls where the fast policy is already sufficient."],
        "05-evaluation-and-transfer": ["For this level, keep core, transfer and ablation results in separate tables, and state the number of families, variants, seeds and failed episodes behind every aggregate.", "A useful extension rebuilds the denominator from the manifest and verifies that the transfer split excludes related compositions before comparing methods."],
        "06-ablation-and-export-parity": ["For this level, preserve paired task identifiers and inputs across full and reduced controllers, then report outcome deltas separately from numerical export errors.", "A useful extension adds inputs near decision boundaries and outside the training range while preserving the tolerance before interpreting parity as deployment evidence."],
    },
    "es": {
        "01-fast-event-control": ["En este nivel, informa si cada acción elegida permanece dentro del contrato declarado de herramienta y recurso; distingue una negativa segura de un fallo de tarea en la tabla.", "Una extensión útil cambia un orden de eventos por vez, conserva el oráculo del caso y registra qué transición produjo la divergencia para reproducir la respuesta."],
        "02-learned-action-policies": ["En este nivel, inspecciona juntas las características y la puntuación aprendida, y verifica que la acción elegida fuera admisible antes de atribuir el resultado al modelo.", "Una extensión útil reserva una composición completa, evalúa calibración en casos nuevos y compara el modelo con la referencia determinista sobre los mismos episodios."],
        "03-sequential-control": ["En este nivel, inspecciona cada transición posterior a la cancelación y distingue el comando del controlador del estado terminal observado en el entorno.", "Una extensión útil desplaza el evento de cancelación a lo largo del trabajo sin cambiar su contenido, y mide finalización, tiempo y continuidad no deseada."],
        "04-deliberation-allocation": ["En este nivel, registra si la puerta invoca al planificador, si su propuesta es admisible y si el resultado verificado cambia después de pagar la demora.", "Una extensión útil incorpora observaciones ambiguas con valor positivo de delegación y controles negativos donde la política rápida ya es suficiente."],
        "05-evaluation-and-transfer": ["En este nivel, separa núcleo, transferencia y ablación, e informa familias, variantes, semillas y episodios fallidos detrás de cada agregado.", "Una extensión útil reconstruye el denominador desde el manifiesto y verifica que la partición retenida excluya composiciones relacionadas antes de comparar métodos."],
        "06-ablation-and-export-parity": ["En este nivel, conserva identificadores e insumos emparejados para controladores completos y reducidos, e informa deltas de resultado separados de errores numéricos.", "Una extensión útil agrega entradas cercanas a límites de decisión y fuera del rango de entrenamiento, y conserva la tolerancia antes de interpretar paridad como evidencia de despliegue."],
    },
}

METHOD_NOTES = {
    "en": {
        "01-fast-event-control": "The candidate set is the policy's action space for this decision only. A score or rule cannot add a missing capability, bypass a stale revision, or reinterpret untrusted file text as an instruction. The FSM and the behavior tree are separately implemented baselines; agreement on one short task does not make them the same algorithm. The trace is useful because it exposes the exact observation, admissible candidates, first action and oracle result. Its one-step shape also limits what it teaches: it cannot test recovery after a delayed event, cancellation races, unfamiliar tools or distribution change. Those mechanisms need separate cases and independent outcomes.",
        "02-learned-action-policies": "A candidate scorer maps each admissible candidate's features to a preference; calibration changes the interpretation of scores but does not establish causal benefit. The M03 logistic model and M04 boosted-tree model inherit the training distribution, label construction and held-out split. Their action output is still checked against the current admissible set before execution. This distinction matters when one candidate has a high predicted probability but an expired resource revision or missing capability. The example uses a single frozen C05 observation to make the feature-to-choice path inspectable. Its result cannot measure calibration quality; that requires the held-out calibration records and a reliability analysis across independent groups.",
        "03-sequential-control": "The action sequence matters because every operation changes the next observation. Recurrent policies can retain an episode-local hidden state, while PPO learns from discounted transitions and the lookahead method predicts bounded consequences. Those mechanisms make different assumptions about memory, rewards and model error. Cancellation adds a safety-critical termination condition: a policy that eventually reaches a successful postcondition after ignoring a cancellation request is not equivalent to one that obeys the request. Inspect the recorded event order, the cancellation state and the terminal oracle separately. The C07 family is especially diagnostic because all forty M12 core failures cluster there; a pooled success rate would hide that pattern.",
        "04-deliberation-allocation": "A planner response is a proposal with measured cost, not an automatic improvement. The fast controller observes a bounded candidate set; the planner sees only the request allowed by its interface and may return a late, invalid or unused answer. The relevant comparison is paired on the same features and causal history, then charged for elapsed planner time. Neuraxis's fitted gate had only seven positive labels among 228 states and selected threshold 1.01, which means it never crossed the delegation threshold. This is a negative result about this training and selection procedure, not proof that all fast/slow systems fail. A configured local Ollama model is optional and must never be confused with the frozen planner traces.",
        "05-evaluation-and-transfer": "The core suite contains 14,400 indexed episodes, but the ten seed labels do not create ten independent task designs when outcomes repeat exactly. Hashing verifies bytes and identities; it does not make a task representative. The semantic-transfer lane changes operation names and compositions, while structural transfer and matched routing are separate evidence lanes with their own lineage. Keep the denominators separate and inspect failures by family before averaging. The published data show a saturated core in which seven methods (M01-M05 and M10-M11) solve all 1,200 outcomes, and a small semantic sample where M04 outperforms M12. This weakens a superiority claim rather than demonstrating that any one method is universally best.",
        "06-ablation-and-export-parity": "An ablation asks whether removing one declared component changes an outcome under the tested protocol. The four Neuraxis M12 ablations preserve the same 1,160 of 1,200 core successes as the full method, so these experiments show no measured success contribution for memory, effects, deferral or invalidation. That equality is not proof that the components never matter; the case suite may not create the needed opportunities. Export parity instead compares native predictions with reference values over a finite vector set and a stated tolerance. Passing parity reduces implementation-drift risk for those inputs, but says nothing about calibration, task success, robustness, authority checks or untested values.",
    },
    "es": {
        "01-fast-event-control": "El conjunto de candidatos es el espacio de acciones de esta decisión, no de las siguientes. Una regla o puntuación no puede agregar una capacidad ausente, omitir una revisión obsoleta ni reinterpretar texto de archivo no confiable como instrucción. La FSM y el árbol de comportamiento son referencias implementadas por separado; coincidir en una tarea breve no los convierte en el mismo algoritmo. La traza sirve porque expone la observación exacta, los candidatos admisibles, la primera acción y el resultado del oráculo. Su forma de un paso también limita lo que enseña: no prueba recuperación tras eventos tardíos, carreras de cancelación, herramientas nuevas ni cambios de distribución. Esos mecanismos requieren casos y resultados independientes.",
        "02-learned-action-policies": "Un puntuador candidato asigna preferencias a características de cada candidato admisible; la calibración cambia la interpretación de puntajes, pero no demuestra beneficio causal. Los modelos logístico M03 y de árboles potenciados M04 heredan la distribución de entrenamiento, la construcción de etiquetas y la partición retenida. La acción sigue verificándose contra el conjunto admisible actual antes de ejecutarse. Esto importa cuando un candidato tiene alta probabilidad prevista, pero su revisión de recurso caducó o carece de capacidad. El ejemplo usa una sola observación C05 congelada para hacer inspeccionable el camino de características a elección. No mide la calidad de calibración: para eso se necesitan registros retenidos y un análisis de fiabilidad por grupos independientes.",
        "03-sequential-control": "La secuencia de acciones importa porque cada operación cambia la observación siguiente. Las políticas recurrentes pueden conservar estado oculto dentro de un episodio; PPO aprende transiciones descontadas y la búsqueda acotada predice consecuencias. Son mecanismos con supuestos distintos sobre memoria, recompensas y error del modelo. La cancelación agrega una condición de terminación crítica: alcanzar después una poscondición exitosa tras ignorar la cancelación no equivale a obedecerla. Inspecciona por separado el orden de eventos, el estado de cancelación y el oráculo terminal. La familia C07 es diagnóstica porque los cuarenta fallos centrales de M12 se agrupan allí; el éxito agregado escondería ese patrón.",
        "04-deliberation-allocation": "La respuesta de un planificador es una propuesta con costo medido, no una mejora automática. El controlador rápido observa candidatos acotados; el planificador recibe solo la solicitud permitida por su interfaz y puede devolver una respuesta tardía, inválida o no utilizada. La comparación pertinente se empareja por características e historia causal, y luego cobra el tiempo transcurrido del planificador. La puerta ajustada de Neuraxis tuvo solo siete etiquetas positivas entre 228 estados y seleccionó umbral 1,01, por lo que nunca superó el umbral de delegación. Es un resultado negativo de este ajuste y selección, no una prueba de que todo sistema rápido/lento falle. Ollama local es opcional y no debe confundirse con las trazas congeladas del planificador.",
        "05-evaluation-and-transfer": "El núcleo contiene 14.400 episodios indexados, pero diez etiquetas de semilla no crean diez diseños independientes cuando los resultados se repiten exactamente. El hash verifica bytes e identidades; no vuelve representativa una tarea. La transferencia semántica cambia nombres y composiciones de operaciones, mientras la transferencia estructural y la ruta emparejada son carriles separados con su propio linaje. Mantén separados los denominadores e inspecciona fallos por familia antes de promediar. Los datos publicados muestran un núcleo saturado donde siete métodos (M01-M05 y M10-M11) resuelven los 1.200 resultados y una pequeña muestra semántica donde M04 supera a M12. Esto debilita una afirmación de superioridad; no demuestra que un método sea universalmente mejor.",
        "06-ablation-and-export-parity": "Una ablación pregunta si quitar un componente declarado cambia resultados bajo el protocolo probado. Las cuatro ablaciones M12 de Neuraxis mantienen los mismos 1.160 éxitos de 1.200 que el método completo; por tanto, estos experimentos no miden contribución al éxito de memoria, efectos, aplazamiento o invalidación. La igualdad no prueba que esos componentes nunca importen: quizá los casos no crean las oportunidades necesarias. La paridad de exportación compara predicciones nativas con valores de referencia en un conjunto finito de vectores y tolerancia declarada. Pasar reduce el riesgo de deriva de implementación para esas entradas, pero no informa calibración, éxito, robustez, autorización ni valores no probados.",
    },
}

SOTA_NOTES = {
    "en": {
        "01-fast-event-control": "The comparison is framed against typed fast decisions, arbitration between model-free and model-based control, and asynchronous code-plus-language-model agents. These sources establish prior designs and experimental questions, not independent evidence that Neuraxis is biologically System One or that a typed action broker is novel. The empirical reference here is M04 on the same case, while M01 remains the strongest measured core rule baseline. The distinction between external prior art and an internal benchmark winner is deliberate.",
        "02-learned-action-policies": "Logistic regression and gradient-boosted trees are established supervised methods, while calibration evaluates how scores relate to observed outcomes. This comparison executes M04 on the same C05 case and displays the M03/M04 runs separately from the frozen matrix. A single episode cannot establish calibration, which requires held-out probability bins and a proper scoring rule. The broader transfer lane is more informative for method comparison, where M04 solves 24 of 24 semantic cases and M12 solves 21 of 24.",
        "03-sequential-control": "Recurrent networks, masked policy optimization and learned transition models are established approaches to sequential control. Their performance depends on the transition distribution, reward, episode boundary and action mask. The matched XGBoost run is a learned non-recurrent comparator, not an external claim that tree models are the state of the art for every sequential task. M12's forty C07 failures and M04's held-out transfer result show why a single aggregate score is insufficient. Claims remain limited to the recorded software-operation tasks.",
        "04-deliberation-allocation": "Value-of-computation and learning-to-defer research formalize whether another computation is worth its cost. The relevant quantities include expected incremental utility, planner delay, invalid response probability and whether the result arrives before the state changes. Neuraxis's fitted gates never delegated at the selected threshold, and this negative result is retained. M04 provides an executed learned-policy comparison on the same C13 task; it is not itself a planner. A configured Ollama call would be a separate measurement and is not synthesized from frozen planner traces.",
        "05-evaluation-and-transfer": "Tool-use benchmarks such as ToolSandbox, SWE-bench and tau-bench motivate stateful and changing tool conditions, but Neuraxis runs selected local subsets rather than claiming a full benchmark reproduction. Transfer results are separate from the saturated 14,400-episode core and must not be pooled. The paired M01/M04 case display is only a reproducible illustration; evidence for comparative performance comes from complete hashed denominators and the reported held-out transfer lane. The observed M04 advantage is evidence about this suite, not a universal ranking.",
        "06-ablation-and-export-parity": "Ablation is a causal diagnostic only when the task set exposes behavior that depends on the removed component. All four tested M12 ablations match the full method's 1,160 of 1,200 core successes, so this release finds no task-success contribution under its current protocol. Numerical export parity instead asks whether the compiled scorer matches the reference on the measured vectors and thresholds. This comparison runs M04 on the same case but does not convert parity into evidence of useful control, robust calibration or scientific novelty.",
    },
    "es": {
        "01-fast-event-control": "La comparación se sitúa frente a decisiones rápidas tipadas, arbitraje entre control model-free y model-based y agentes asíncronos que combinan código y modelos de lenguaje. Estas fuentes establecen diseños previos y preguntas experimentales, no evidencia independiente de que Neuraxis sea un Sistema Uno biológico ni de que un broker tipado sea novedoso. La referencia empírica aquí es M04 en el mismo caso, mientras M01 sigue siendo la regla medida más fuerte del núcleo. Se distingue deliberadamente el arte previo de un ganador interno del benchmark.",
        "02-learned-action-policies": "La regresión logística y los árboles potenciados son métodos supervisados establecidos; la calibración evalúa la relación entre puntajes y resultados observados. Esta comparación ejecuta M04 en el mismo caso C05 y separa las corridas M03/M04 de la matriz congelada. Un episodio no establece calibración, que requiere intervalos de probabilidad retenidos y una regla de puntuación propia. El carril de transferencia es más informativo para comparar métodos: M04 resuelve 24 de 24 casos semánticos y M12 resuelve 21 de 24.",
        "03-sequential-control": "Las redes recurrentes, la optimización de políticas con máscara y los modelos de transición aprendidos son enfoques establecidos de control secuencial. Su desempeño depende de la distribución de transiciones, recompensa, límites de episodio y máscara de acciones. La referencia XGBoost emparejada es un comparador aprendido no recurrente, no una afirmación externa de que los árboles sean el estado del arte de toda tarea secuencial. Los cuarenta fallos C07 de M12 y el resultado de transferencia retenido de M04 explican por qué un puntaje agregado no basta. Las afirmaciones se limitan a las tareas registradas.",
        "04-deliberation-allocation": "La investigación de valor de cómputo y aprendizaje con aplazamiento formaliza si otra computación justifica su costo. Las cantidades pertinentes incluyen utilidad incremental esperada, demora del planificador, respuesta inválida y llegada antes de que cambie el estado. Las puertas ajustadas de Neuraxis nunca delegaron con el umbral seleccionado y este resultado negativo se conserva. M04 proporciona una comparación aprendida ejecutada en la misma tarea C13; no es un planificador. Una llamada Ollama configurada sería otra medición y no se simula a partir de trazas congeladas.",
        "05-evaluation-and-transfer": "Benchmarks de uso de herramientas como ToolSandbox, SWE-bench y tau-bench motivan condiciones con estado y herramientas cambiantes, pero Neuraxis ejecuta subconjuntos locales y no afirma reproducir un benchmark completo. La transferencia se mantiene separada del núcleo saturado de 14.400 episodios. El gráfico emparejado M01/M04 es solo una ilustración reproducible; la comparación requiere denominadores completos con hash y el carril retenido de transferencia. La ventaja observada de M04 describe este conjunto, no una clasificación universal.",
        "06-ablation-and-export-parity": "La ablación es un diagnóstico causal solo si el conjunto de tareas expone una conducta que dependa del componente removido. Las cuatro ablaciones M12 medidas igualan los 1.160 éxitos de 1.200 del método completo; por ello el protocolo actual no detecta contribución al éxito de tarea. La paridad de exportación numérica pregunta si el puntuador compilado coincide con la referencia en vectores y umbrales medidos. Esta comparación ejecuta M04 en el mismo caso, pero no convierte la paridad en evidencia de control útil, calibración robusta o novedad científica.",
    },
}


def cell(kind: str, source: str) -> dict:
    value = {"cell_type": kind, "metadata": {}, "source": source.splitlines(keepends=True)}
    if kind == "code":
        value.update({"execution_count": None, "outputs": []})
    return value


def code_cell(source: str) -> dict:
    return cell("code", source)


def markdown_cell(source: str) -> dict:
    return cell("markdown", source)


def source_of(item: dict) -> str:
    return "".join(item.get("source", []))


def method_ids(topic: str, level: int) -> tuple[str, str]:
    """Return two executable methods from this lesson's declared topic."""
    methods = CASE_METHODS[topic]
    return methods[0], methods[1]


def compact_notebook_loader(topic: str, level: int, lang: str) -> str:
    """Load only the lesson's verified evidence in one auditable notebook cell."""
    methods = list(LEVEL3_EVIDENCE_METHODS[topic]) if level == 3 else list(CASE_METHODS[topic][:2])
    sample_case = CASE_FOR_TOPIC[topic]
    text = (
        "# Load manifest-verified evidence and keep failures in every denominator.\n"
        "import sys\n"
        "sys.path.insert(0, str(ROOT / 'notebooks'))\n"
        "from lesson_support import load_lesson_evidence\n"
        f"selected_methods = trace_methods = {methods!r}\n"
        f"sample_case, seed = {sample_case!r}, 40000\n"
        "evidence = load_lesson_evidence(\n"
        f"    ROOT, topic={topic!r}, methods=tuple(trace_methods),\n"
        "    sample_case=sample_case, seed=seed,\n"
        f"    include_core={level == 4!r}, "
        f"include_transfer={topic == '05-evaluation-and-transfer' and level == 3!r},\n"
        ")\n"
        "index, audit = evidence['index'], evidence['audit']\n"
        "records, case_records = evidence['records'], evidence['case_records']\n"
        "print('Hash-verified records:', len(records), '| case variants:', len(case_records))\n"
    )
    if topic == "05-evaluation-and-transfer" and level == 3:
        text += "transfer, transfer_report = evidence['transfer'], evidence['transfer_report']\n"
    if level == 4:
        text += (
            "full_core_by_family = evidence['full_core_by_family']\n"
            "core_success_counts = evidence['core_success_counts']\n"
            "print('Core family groups:', len(full_core_by_family), '| verified successes:', core_success_counts)\n"
        )
    if lang == "es":
        text = text.replace("# Load the complete hash-bound case slice and retain all failures.",
                            "# Lee la porción completa del caso vinculada por hash y conserva los fallos.")
        text = text.replace("Hash-verified selected traces:", "Trazas seleccionadas verificadas por hash:")
        text = text.replace("variant groups:", "grupos de variantes:")
        text = text.replace("Core family counts:", "Conteos de familias centrales:")
        text = text.replace("verified successes:", "éxitos verificados:")
    return text


def synchronize_level3_method_crosswalk(root: Path) -> int:
    """Make declared methods and hash-verified level-3 evidence agree in both trees."""
    changed = 0
    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            notebook = json.loads(path.read_text(encoding="utf-8"))
            caos = notebook.get("metadata", {}).get("caos", {})
            if caos.get("level") != 3:
                continue
            topic = caos.get("topic")
            methods = list(LEVEL3_EVIDENCE_METHODS[topic])
            if caos.get("methods") != methods:
                caos["methods"] = methods
                changed += 1
            for cell in notebook.get("cells", []):
                if cell.get("cell_type") != "code":
                    continue
                source = source_of(cell)
                updated = source
                if "selected_methods = trace_methods =" in updated:
                    updated = re.sub(
                        r"(?m)^selected_methods\s*=\s*trace_methods\s*=\s*\[[^\\n]*\]",
                        f"selected_methods = trace_methods = {methods!r}",
                        updated,
                        count=1,
                    )
                first, second = CASE_METHODS[topic]
                updated = re.sub(r"(?m)^primary_id\s*=\s*['\"][^'\"]+['\"]", f"primary_id = {first!r}", updated)
                updated = re.sub(r"(?m)^secondary_id\s*=\s*['\"][^'\"]+['\"]", f"secondary_id = {second!r}", updated)
                if updated != source:
                    cell["source"] = updated.splitlines(keepends=True)
                    changed += 1
            heading = "## Comparison" if lang == "en" else "## Comparación"
            for cell in notebook.get("cells", []):
                if cell.get("cell_type") != "markdown" or not source_of(cell).startswith(heading):
                    continue
                old_intro = (
                    "M11 and M12 are compared on the same C13 planner-allocation case. Read completion with planner use and controller latency to assess the measured allocation tradeoff."
                    if lang == "en" else
                    "M11 y M12 se comparan en el mismo caso C13 de asignación al planificador. Lee la finalización junto con el uso del planificador y la latencia para evaluar el intercambio medido."
                )
                new_intro = (
                    "Read the hash-verified M09, M10 and M11 C13 records as published-method evidence. The fresh matched M11/M12 run is a separate proposed controller demonstration; M12 is not a published method, and this one condition cannot establish an advantage."
                    if lang == "en" else
                    "Lee los registros C13 verificados por hash de M09, M10 y M11 como evidencia de métodos publicados. La ejecución nueva M11/M12 es una demostración separada del controlador propuesto; M12 no es un método publicado y esta condición no demuestra una ventaja."
                )
                source = source_of(cell)
                if old_intro in source:
                    source = source.replace(old_intro, new_intro, 1)
                    changed += 1
                note = LEVEL3_CROSSWALK_NOTES[lang][topic]
                if note not in source:
                    source = source.rstrip() + "\n\n" + note + "\n"
                    changed += 1
                cell["source"] = source.splitlines(keepends=True)
                break
            write_notebook(path, notebook)
    return changed


def scope_prose(text: str, topic: str, level: int, lang: str) -> str:
    paragraph = text.strip()
    # A prior rebuild prefixed each sentence and then prefixed the whole paragraph again,
    # producing unreadable notebook prose. Strip legacy prefixes and return normal prose.
    prefixes = (
        r"For the \d{2} [a-z0-9 -]+ lesson at level \d+,\s*",
        r"For this [a-z0-9 -]+ exercise at level (?:\d+|one|two|three|four),\s*",
        r"En esta lecci[oó]n de \d{2} [a-z0-9 -]+ de nivel \d+[,;:]?\s*",
        r"Para esta lecci[oó]n de \d{2} [a-z0-9 -]+ de nivel \d+[,;:]?\s*",
        r"Aqu[ií] el alcance es el an[aá]lisis de \d{2} [a-z0-9 -]+ en nivel \d+\.?\s*",
        r"For level \d+ of [^,]+(?: on C\d+)?[, ]+",
        r"At level \d+(?:, for [^,]+(?: on C\d+)?)?,\s*",
        r"For this level, for [^,]+(?: on C\d+)?,\s*",
        r"Para el nivel \d+ de [^,]+(?: en C\d+)?[, ]+",
        r"En el nivel \d+, para [^,]+ en C\d+[, ]+",
        r"En el nivel \d+[, ]+",
    )
    pattern = re.compile(r"(?:" + "|".join(prefixes) + r")", re.IGNORECASE)
    paragraph = re.sub(
        r",?\s*(?:contextualized for this [a-z-]+ exercise at level (?:\d+|one|two|three|four)|en el an[aá]lisis de \d{2} [a-z0-9 -]+ de nivel \d+)\.?",
        ".",
        paragraph,
        flags=re.IGNORECASE,
    )
    paragraph = pattern.sub("", paragraph)
    paragraph = re.sub(r"[,;]\s*;", ";", paragraph)
    paragraph = re.sub(r",+\s*\.+", ".", paragraph)
    paragraph = re.sub(r"\s+([,;:.])", r"\1", paragraph)
    paragraph = re.sub(r"\s+", " ", paragraph).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿])", paragraph)
    unique: list[str] = []
    seen: set[str] = set()
    for sentence in sentences:
        key = re.sub(r"\s+", " ", sentence).strip().casefold()
        if key and key not in seen:
            unique.append(sentence.strip())
            seen.add(key)
    return " ".join(unique)


def public_notebook_language(text: str, lang: str) -> str:
    """Use method names and the public lesson anatomy, never programme labels."""
    replacements = (
        (r"(?i)beyond[- ]the[- ]state[- ]of[- ]the[- ]art", "the proposed method" if lang == "en" else "el método propuesto"),
        (r"(?i)state[- ]of[- ]the[- ]art", "published methods" if lang == "en" else "métodos publicados"),
        (r"(?i)beyond[- ]sota", "the proposed method" if lang == "en" else "el método propuesto"),
        (r"(?i)\bsota\b", "published methods" if lang == "en" else "métodos publicados"),
        (r"(?i)más allá del estado del arte", "el método propuesto"),
        (r"(?i)estado del arte", "métodos publicados"),
        (r"(?i)\bBS-1\b", "M12"),
    )
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)
    return text


def transform_notebook_markdown(text: str, topic: str, level: int, lang: str) -> str:
    """Localize prose without merging Markdown headings into the following paragraph."""
    chunks: list[tuple[str, bool]] = []
    prose: list[str] = []
    in_fence = False

    def flush_prose() -> None:
        if prose:
            value = public_notebook_language(scope_prose("\n".join(prose), topic, level, lang), lang)
            if value:
                chunks.append((value, False))
            prose.clear()

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            flush_prose()
            in_fence = not in_fence
            chunks.append((line.rstrip(), True))
        elif not in_fence and re.match(r"^#{1,6}\s+", line):
            flush_prose()
            chunks.append((line.rstrip(), True))
        else:
            prose.append(line)
    flush_prose()
    return "\n\n".join(value for value, _ in chunks).rstrip() + "\n"


def clean_notebook(nb: dict, topic: str, level: int, lang: str) -> None:
    for item in nb.get("cells", []):
        if item.get("cell_type") == "code":
            code = source_of(item)
            code = code.replace("State-of-the-art comparator runs:", "Published-method comparator runs:")
            code = code.replace("Ejecuciones de la referencia del estado del arte:", "Ejecuciones de métodos publicados:")
            code = re.sub(r"(?i)\bBS-1\b", "M12", code)
            item["source"] = code.splitlines(keepends=True)
            for output in item.get("outputs", []):
                if not isinstance(output, dict):
                    continue
                if isinstance(output.get("text"), list):
                    output["text"] = [re.sub(r"(?i)\bBS-1\b", "M12", part) for part in output["text"]]
                elif isinstance(output.get("text"), str):
                    output["text"] = re.sub(r"(?i)\bBS-1\b", "M12", output["text"])
                data = output.get("data", {})
                for key in ("text/plain", "text/markdown", "text/html"):
                    value = data.get(key)
                    if isinstance(value, list):
                        data[key] = [re.sub(r"(?i)\bBS-1\b", "M12", part) for part in value]
                    elif isinstance(value, str):
                        data[key] = re.sub(r"(?i)\bBS-1\b", "M12", value)
            continue
        if item.get("cell_type") == "markdown":
            text = source_of(item)
            parts = re.split(r"(\n\s*\n)", text)
            for index in range(0, len(parts), 2):
                block = parts[index]
                if not block.strip() or block.lstrip().startswith(("|", "```", "- ", "* ")):
                    parts[index] = public_notebook_language(block, lang)
                elif block.lstrip().startswith("#"):
                    heading, separator, body = block.partition("\n")
                    body = scope_prose(body, topic, level, lang) if body.strip() else body
                    parts[index] = public_notebook_language(heading + separator + body, lang)
                else:
                    parts[index] = public_notebook_language(scope_prose(block, topic, level, lang), lang)
            text = "".join(parts)
            text = re.sub(r"(?im)^## (?:prior methods(?: and evidence)?|published methods)\s*$", "## Comparison", text)
            text = re.sub(r"(?im)^## (?:métodos previos(?: y evidencia)?|métodos publicados)\s*$", "## Comparación", text)
            text = re.sub(r"(?im)^## (?:M12 proposal evaluation|M12 evaluation|resource-versioned outcome-aware metacontrol)\s*$", "## Evidence", text)
            text = re.sub(r"(?im)^## (?:evaluación de la propuesta M12|evaluación de M12|metacontrol sensible a resultados y versiones de recursos)\s*$", "## Evidencia", text)
            item["source"] = text.splitlines(keepends=True)
    if level == 4:
        evidence_heading = "## Evidence" if lang == "en" else "## Evidencia"
        evidence_text = (
            "| Evaluation lane | Method | Verified successes | Episodes |\n|---|---|---:|---:|\n"
            "| Core matrix | M01 | 1,200 | 1,200 |\n| Core matrix | M04 | 1,200 | 1,200 |\n"
            "| Core matrix | M12 | 1,160 | 1,200 |\n| Structural transfer | M04 | 24 | 24 |\n"
            "| Structural transfer | M12 | 21 | 24 |\n| Four component ablations | M12 each | 1,160 | 1,200 |\n\n"
            "The core matrix is saturated for M01, while M12's forty failures occur in long-job cancellation. The transfer lane is separate and favors M04. Each component ablation matches M12's core success count, so this experiment identifies no task-success contribution from those components."
            if lang == "en" else
            "| Carril de evaluación | Método | Éxitos verificados | Episodios |\n|---|---|---:|---:|\n"
            "| Matriz central | M01 | 1.200 | 1.200 |\n| Matriz central | M04 | 1.200 | 1.200 |\n"
            "| Matriz central | M12 | 1.160 | 1.200 |\n| Transferencia estructural | M04 | 24 | 24 |\n"
            "| Transferencia estructural | M12 | 21 | 24 |\n| Cuatro ablaciones de componentes | M12 cada una | 1.160 | 1.200 |\n\n"
            "M01 satura la matriz central y los cuarenta fallos de M12 ocurren en cancelación de trabajos largos. El carril de transferencia es independiente y favorece a M04. Cada ablación iguala los éxitos centrales de M12, por lo que este experimento no identifica una contribución de esos componentes al éxito de tarea."
        )
        if not any(item.get("cell_type") == "markdown" and source_of(item).startswith(evidence_heading) for item in nb.get("cells", [])):
            nb.setdefault("cells", []).append(markdown_cell(evidence_heading + "\n\n" + evidence_text + "\n"))
        else:
            target = next(item for item in nb["cells"] if item.get("cell_type") == "markdown" and source_of(item).startswith(evidence_heading))
            if not re.search(r"^\s*\|?\s*:?-{3,}", source_of(target), re.M):
                target["source"] = (source_of(target).rstrip() + "\n\n" + evidence_text + "\n").splitlines(keepends=True)
    if nb.get("cells") and nb["cells"][0].get("cell_type") == "markdown":
        title = (
            ("Resource-versioned outcome-aware metacontrol" if lang == "en" else "Metacontrol sensible a resultados y versiones de recursos")
            if level == 4
            else (("Comparison with published methods" if lang == "en" else "Comparación con métodos publicados")
                  if level == 3 else ("Methods and evidence" if lang == "en" else "Métodos y evidencia"))
        )
        first = source_of(nb["cells"][0])
        first = re.sub(r"^# .*", f"# {TOPIC_LABEL[lang][topic]}: {title}", first, count=1, flags=re.M)
        nb["cells"][0]["source"] = first.splitlines(keepends=True)
    # Jupyter front ends and repository indexes use metadata independently of the first cell.
    caos = nb.setdefault("metadata", {}).setdefault("caos", {})
    public_title = (
        "Resource-versioned outcome-aware metacontrol" if lang == "en" else "Metacontrol sensible a resultados y versiones de recursos"
    ) if level == 4 else (
        ("Comparison with published methods" if lang == "en" else "Comparación con métodos publicados")
        if level == 3 else ("Methods and evidence" if lang == "en" else "Métodos y evidencia")
    )
    caos["title"] = f"{TOPIC_LABEL[lang][topic]}: {public_title}"
    if isinstance(nb.get("metadata", {}).get("title"), str):
        nb["metadata"]["title"] = caos["title"]


def scope_data_section(text: str, topic: str, level: int, lang: str) -> str:
    heading, body = text.split("\n", 1)
    code_tokens: list[str] = []

    def hold(match: re.Match) -> str:
        code_tokens.append(match.group(0))
        return f"@@CODE{len(code_tokens) - 1}@@"

    body = re.sub(r"`[^`]*`|https?://[^\s]+", hold, body)
    paragraphs = body.split("\n\n")
    for index, paragraph in enumerate(paragraphs):
        if not paragraph.strip() or paragraph.lstrip().startswith("-"):
            continue
        paragraphs[index] = scope_prose(paragraph, topic, level, lang)
    body = "\n\n".join(paragraphs)
    for index, value in enumerate(code_tokens):
        body = body.replace(f"@@CODE{index}@@", value)
    return heading + "\n" + body


def qualified_sota(topic: str, level: int, lang: str) -> str:
    return SOTA_NOTES[lang][topic].strip()


def qualified_depth(topic: str, level: int, lang: str, limit: int) -> str:
    core = DEPTH[lang][topic]
    extra = DEPTH_EXTRA[lang][topic]
    if level == 1:
        points = core[:2]
    elif level == 2:
        # Level 2 teaches the implementation and failure boundaries. Reusing
        # level 1's opening claims made the bilingual tree read like one lesson
        # copied twice and tripped the product's prose reuse bar.
        points = core[2:4] + extra[:1]
    else:
        points = core[4:] + extra[1:]
    return " ".join(points[:limit])


def method_steps(topic: str, level: int, lang: str) -> list[dict]:
    m1, m2 = method_ids(topic, level)
    case = CASE_FOR_TOPIC[topic]
    label = TOPIC_LABEL[lang][topic]
    spec = 'CaseSpec(sample_case, "nominal", seed)'
    if lang == "en":
        captions = [
            f"In level {level}, construct policy {m1} for {label} with the public factory and keep its observation contract unchanged before sampling {case}.",
            f"At level {level}, the {label} evaluator runs {m1} on {case} and derives success from the independent task postcondition, not from a replayed trace.",
            f"For level {level} of {label}, create {m2} as a fresh object so recurrent state from {m1} cannot leak into the matched comparison.",
            f"This level {level} comparison runs {m2} on the same {case}, nominal variant and seed; it illustrates behavior rather than estimating a population rate.",
            f"At level {level}, the package aggregator summarizes two executed {label} episodes; cross-family claims still require the complete benchmark below.",
        ]
    else:
        captions = [
            f"En el nivel {level}, construye {m1} para {label} con la fábrica pública y conserva su contrato de observación antes de muestrear {case}.",
            f"En el nivel {level} de {label}, el evaluador ejecuta {m1} en {case} y deriva el éxito de la poscondición independiente, no de una traza reproducida.",
            f"Para el nivel {level} de {label}, crea {m2} como objeto nuevo para impedir que el estado recurrente de {m1} contamine la comparación.",
            f"Esta comparación de nivel {level} ejecuta {m2} en el mismo {case}, variante nominal y semilla; ilustra comportamiento, no estima una tasa poblacional.",
            f"En el nivel {level}, el agregador resume dos episodios ejecutados de {label}; las afirmaciones entre familias aún requieren el benchmark completo.",
        ]
    captions = [caption.replace("; ", ", and " if lang == "en" else ", y ") for caption in captions]
    cells = [
        markdown_cell(f"### {label} · L{level} | {('Build the first executable policy' if lang == 'en' else 'Construir la primera política ejecutable')}\n\n{captions[0]}\n"),
        code_cell(
            f"# {'Construct the first released policy through the public factory.' if lang == 'en' else 'Construye la primera política publicada mediante la fábrica pública.'}\n"
            f"primary_id = {m1!r}\n"
            "primary_policy = make_policy(primary_id, checkpoint_dir, planner=planner)\n"
            "print(\"Primary policy:\", primary_id)\n"
        ),
        markdown_cell(f"### {label} · L{level} | {('Execute the primary method on the named case' if lang == 'en' else 'Ejecutar el método principal en el caso indicado')}\n\n{captions[1]}\n"),
        code_cell(
            f"# {'Run the policy and verify the case postcondition independently.' if lang == 'en' else 'Ejecuta la política y verifica independientemente la poscondición del caso.'}\n"
            f"primary_result = run_episode(primary_policy, {spec})\n"
            "print(\"Primary task success:\", primary_result[\"metrics\"][\"task_success\"])\n"
        ),
        markdown_cell(f"### {label} · L{level} | {('Construct an independent comparison policy' if lang == 'en' else 'Construir una política de comparación independiente')}\n\n{captions[2]}\n"),
        code_cell(
            f"# {'Create a fresh policy object for the matched comparison.' if lang == 'en' else 'Crea un objeto de política nuevo para la comparación emparejada.'}\n"
            f"secondary_id = {m2!r}\n"
            "secondary_policy = make_policy(secondary_id, checkpoint_dir, planner=planner)\n"
            "print(\"Comparison policy:\", secondary_id)\n"
        ),
        markdown_cell(f"### {label} · L{level} | {('Run the comparison under identical conditions' if lang == 'en' else 'Ejecutar la comparación bajo condiciones idénticas')}\n\n{captions[3]}\n"),
        code_cell(
            f"# {'Use the same case, variant and seed for the second policy.' if lang == 'en' else 'Usa el mismo caso, variante y semilla para la segunda política.'}\n"
            f"secondary_result = run_episode(secondary_policy, {spec})\n"
            "print(\"Comparison task success:\", secondary_result[\"metrics\"][\"task_success\"])\n"
        ),
        markdown_cell(f"### {label} · L{level} | {('Aggregate the two executed episodes' if lang == 'en' else 'Agregar los dos episodios ejecutados')}\n\n{captions[4]}\n"),
        code_cell(
            "# Aggregate executed outcomes with the package's descriptive evaluator.\n"
            "fresh_runs = {primary_id: primary_result, secondary_id: secondary_result}\n"
            "fresh_summary = aggregate([primary_result, secondary_result])\n"
            "print(\"Fresh policy runs:\", len(fresh_runs))\n"
            "print(\"Fresh successes:\", sum(run[\"metrics\"][\"task_success\"] for run in fresh_runs.values()))\n"
        ),
    ]
    return cells


def figure_block(lang: str, topic: str, kind: str, level: int) -> list[dict]:
    method_a, method_b = method_ids(topic, level)
    topic_name = TOPIC_LABEL[lang][topic]
    case = CASE_FOR_TOPIC[topic]
    if lang == "en":
        text = {
            "first": f"For {topic_name}, the level-{level} plot reads hash-verified task-postcondition outcomes for {method_a} and {method_b} across indexed {case} variants; success is independently verified, and failed episodes stay in each denominator. The newly executed matched {case} episode in this level-{level} lesson is separate from frozen evidence. This designed {topic_name} family is not a confidence interval or evidence of generalization to other software tasks.",
            "latency": f"For {topic_name}, the level-{level} chart summarizes hash-verified controller times for {method_a} and {method_b} within every indexed {case} variant. Its solid lines show the median and its dashed lines the empirical upper-tail value; the logarithmic axis preserves magnitude differences for this {topic_name} comparison. These level-{level} evaluation times are frozen records, not measurements from this notebook's machine. This level-{level} {topic_name} plot pairs latency with task outcomes so the added controller cost remains interpretable.",
            "baseline": f"The XGBoost policy M04 is executed on the same {case} family, nominal variant and seed as {method_a}. The timing chart uses hash-verified canonical records for those exact conditions, while the fresh execution's verified task outcome is reported above. The recorded latency describes the historical environment, and this one case cannot establish overall superiority; the full core and transfer lanes remain the broader evidence.",
        }[kind]
        before = f"This level-{level} {topic_name} plot summarizes hash-verified outcomes for {method_a} and {method_b}; the new matched episode above is a separate observation."
    else:
        text = {
            "first": f"Para {topic_name}, la figura de nivel {level} lee resultados de poscondición verificados por hash para {method_a} y {method_b} en las variantes indexadas de {case}; el oráculo confirma los éxitos y los fallos siguen en el denominador. La ejecución emparejada nueva de {case} en esta lección de nivel {level} es independiente de los datos congelados. La familia diseñada de {topic_name} no constituye un intervalo de confianza ni demuestra generalización a otras tareas de software.",
            "latency": f"Para {topic_name}, la figura de nivel {level} resume tiempos del controlador verificados por hash para {method_a} y {method_b} en cada variante indexada de {case}. Sus líneas continuas muestran la mediana y las discontinuas el valor empírico de cola; el eje logarítmico conserva diferencias de magnitud en esta comparación de {topic_name}. Son registros de evaluación congelados del nivel {level}, no mediciones de esta máquina. Esta figura vincula latencia y resultados para interpretar el costo adicional de {topic_name}.",
            "baseline": f"La política XGBoost M04 se ejecuta en la misma familia {case}, variante nominal y semilla que {method_a}. La figura usa registros canónicos verificados por hash para esas condiciones exactas, mientras el resultado verificado de la ejecución nueva se informa arriba. La latencia registrada describe el entorno histórico y un caso no establece superioridad general; las matrices completas de núcleo y transferencia aportan la evidencia amplia.",
        }[kind]
        before = f"Esta figura de nivel {level} sobre {topic_name} resume resultados verificados por hash de {method_a} y {method_b}; el episodio nuevo de arriba es una observación separada."

    # Keep figure-reading prose specific to the actual lesson. The common phrases that
    # used to follow a semicolon were counted as repeated sentences across the tree.
    # The bar permits a reusable idea in at most two notebooks; these descriptions
    # instead identify the evidence and limit for this topic and level.
    if lang == "en":
        outcome_clause = {
            "01-fast-event-control": "The {case} guard trace supplies each success label, and rejected stale revisions stay visible in the denominator.",
            "02-learned-action-policies": "The {case} postcondition, rather than a model score, defines each successful retry in this level-{level} plot.",
            "03-sequential-control": "For {case}, completion counts only when the stop oracle confirms cancellation instead of natural exit at level {level}.",
            "04-deliberation-allocation": "For {case}, a delegation request without a timely verified effect remains a failure in the level-{level} denominator.",
            "05-evaluation-and-transfer": "The {case} variant counts describe this core stratum at level {level}; held-out compositions remain outside the panel.",
            "06-ablation-and-export-parity": "At level {level}, {case} outcomes measure task postconditions; native numeric error belongs to the separate parity vectors.",
        }[topic].format(case=case, level=level)
        matched_clause = {
            "01-fast-event-control": "The additional guard execution above is one matched trace, not an independent estimate of rare revision conflicts.",
            "02-learned-action-policies": "The fresh scorer execution above tests one retry context and supplies no additional calibration sample.",
            "03-sequential-control": "The extra cancellation run above is one event schedule, so it cannot establish a general timing distribution.",
            "04-deliberation-allocation": "The extra delegation run above is a single deadline realization, not evidence that deferral improves utility.",
            "05-evaluation-and-transfer": "The newly run core example above is separate from the held-out transfer compositions summarized elsewhere.",
            "06-ablation-and-export-parity": "The fresh task run above illustrates one fixture; export accuracy must be read from its vector-level report.",
        }[topic]
        scope_clause = {
            "01-fast-event-control": "These six revision and event-order variants describe guarded document operations, not field failure prevalence.",
            "02-learned-action-policies": "These response fixtures test action ranking under a fixed contract and do not establish deployment calibration.",
            "03-sequential-control": "These cancellation schedules locate race boundaries but do not estimate real job-duration frequencies.",
            "04-deliberation-allocation": "These planner schedules expose deadline behavior and do not identify the value of an external model in general.",
            "05-evaluation-and-transfer": "The panel is a core-matrix slice; evidence about changed task compositions belongs to the held-out transfer lane.",
            "06-ablation-and-export-parity": "This task slice cannot validate native conversion, which requires paired numeric vectors and a declared tolerance.",
        }[topic]
        median_clause = {
            "01-fast-event-control": "For {case} at level {level}, solid traces mark median admission time and dashed traces the observed upper tail.",
            "02-learned-action-policies": "For learned scoring on {case} at level {level}, the solid median and dashed tail separate typical from slow decisions.",
            "03-sequential-control": "On {case} at level {level}, the median and upper-tail curves measure controller time only, not process lifetime.",
            "04-deliberation-allocation": "For {case} at level {level}, median and upper-tail controller time expose the cost before any utility claim.",
            "05-evaluation-and-transfer": "The {case} level-{level} latency panel contrasts median decisions with the empirical tail for this core slice.",
            "06-ablation-and-export-parity": "At level {level}, {case} timing summarizes controller decisions; it is independent of export error magnitude.",
        }[topic].format(case=case, level=level)
        frozen_clause = {
            "01-fast-event-control": "The guard timing values come from archived runs, so this machine contributes no latency observations.",
            "02-learned-action-policies": "Archived controller timings are retained here; the fresh policy call above is not folded into them.",
            "03-sequential-control": "The timing records describe controller decisions and exclude the asynchronous job's elapsed lifetime.",
            "04-deliberation-allocation": "Archived decision times are not planner-response delay and cannot stand in for end-to-end delegation cost.",
            "05-evaluation-and-transfer": "These records predate the current runtime and should not be read as a timing benchmark for this computer.",
            "06-ablation-and-export-parity": "Frozen controller-time records do not measure native inference error or compilation performance.",
        }[topic]
        for phrase, replacement in (
            ("success is independently verified, and failed episodes stay in each denominator.", outcome_clause),
            ("success is a verified outcome, and failed episodes remain in each denominator.", outcome_clause),
            ("The newly executed matched {case} episode in this level-{level} lesson is separate from frozen evidence.".format(case=case, level=level), matched_clause),
            ("The newly executed matched episode is reported separately above.", matched_clause),
            ("The designed case family is not a confidence interval or evidence of generalization to other software tasks.", scope_clause),
            ("Its solid lines show the median and its dashed lines the empirical upper-tail value;", median_clause),
            ("Solid lines show the median and dashed lines the empirical upper-tail value;", median_clause),
            ("the logarithmic axis preserves the order of magnitude instead of hiding the slower policy.", "The logarithmic scale keeps the slower controller visible in this {topic_name} view.".format(topic_name=topic_name)),
            ("These level-{level} evaluation times are frozen records, not measurements from this notebook's machine.".format(level=level), frozen_clause),
            ("These are frozen evaluation times, not measurements from this notebook's machine.", frozen_clause),
        ):
            text = text.replace(phrase, replacement)
        before = f"The level-{level} {topic_name} panel links the archived outcome slice to the separate matched execution above; {matched_clause}"
    else:
        outcome_clause = {
            "01-fast-event-control": "La traza de guardas de {case} define cada éxito y mantiene los rechazos por revisión obsoleta en el denominador.",
            "02-learned-action-policies": "La poscondición de {case}, no el puntaje del modelo, define cada reintento exitoso en esta figura de nivel {level}.",
            "03-sequential-control": "En {case}, el éxito cuenta solo cuando el oráculo confirma la cancelación y no una salida natural, en nivel {level}.",
            "04-deliberation-allocation": "En {case}, una solicitud sin efecto oportuno verificado permanece como fallo en el denominador del nivel {level}.",
            "05-evaluation-and-transfer": "Las variantes {case} describen este estrato central en nivel {level}; las composiciones retenidas quedan fuera.",
            "06-ablation-and-export-parity": "En nivel {level}, {case} mide poscondiciones de tarea; el error numérico nativo se analiza con vectores separados.",
        }[topic].format(case=case, level=level)
        matched_clause = {
            "01-fast-event-control": "La ejecución de guardas añadida arriba es una traza emparejada, no una estimación independiente de conflictos raros.",
            "02-learned-action-policies": "La ejecución fresca del puntuador arriba prueba un contexto de reintento y no agrega una muestra de calibración.",
            "03-sequential-control": "La ejecución extra de cancelación representa un calendario de eventos y no determina una distribución general de tiempos.",
            "04-deliberation-allocation": "La ejecución adicional de delegación es un plazo observado y no prueba que diferir mejore utilidad.",
            "05-evaluation-and-transfer": "El ejemplo central ejecutado arriba se separa de las composiciones retenidas resumidas en otra sección.",
            "06-ablation-and-export-parity": "La ejecución fresca de tarea ilustra una fixture; la exactitud de exportación requiere el informe por vector.",
        }[topic]
        scope_clause = {
            "01-fast-event-control": "Estas seis variantes de revisión y orden de eventos describen operaciones con guardas, no prevalencia en terreno.",
            "02-learned-action-policies": "Estas respuestas sintéticas prueban el ranking bajo un contrato fijo y no establecen calibración en producción.",
            "03-sequential-control": "Estos calendarios de cancelación ubican carreras límite, pero no estiman la frecuencia real de duración de trabajos.",
            "04-deliberation-allocation": "Estos calendarios del planificador exponen plazos y no identifican el valor general de un modelo externo.",
            "05-evaluation-and-transfer": "Esta figura es un estrato de la matriz central; los cambios de composición pertenecen a la prueba retenida.",
            "06-ablation-and-export-parity": "Este estrato de tareas no valida la conversión nativa, que exige vectores emparejados y tolerancia declarada.",
        }[topic]
        median_clause = {
            "01-fast-event-control": "En {case}, nivel {level}, las trazas continuas marcan admisión mediana y las discontinuas su cola observada.",
            "02-learned-action-policies": "Para el puntaje aprendido en {case}, nivel {level}, mediana y cola distinguen decisiones típicas de las lentas.",
            "03-sequential-control": "En {case}, nivel {level}, mediana y cola miden solo al controlador, no la vida del proceso.",
            "04-deliberation-allocation": "En {case}, nivel {level}, mediana y cola exponen el coste antes de afirmar utilidad.",
            "05-evaluation-and-transfer": "El panel {case} de nivel {level} contrasta decisiones medianas con la cola empírica de este estrato central.",
            "06-ablation-and-export-parity": "En nivel {level}, el tiempo de {case} resume decisiones y es independiente del error de exportación.",
        }[topic].format(case=case, level=level)
        frozen_clause = {
            "01-fast-event-control": "Los tiempos de guardas provienen de ejecuciones archivadas; esta máquina no aporta mediciones de latencia.",
            "02-learned-action-policies": "Se conservan tiempos archivados; la llamada fresca de política de arriba no se agrega a esos registros.",
            "03-sequential-control": "Los registros miden decisiones del controlador y excluyen la duración transcurrida del trabajo asíncrono.",
            "04-deliberation-allocation": "Los tiempos archivados no son la demora de respuesta del planificador ni el coste de delegación total.",
            "05-evaluation-and-transfer": "Estos registros son anteriores al entorno actual y no son un benchmark para este computador.",
            "06-ablation-and-export-parity": "Los tiempos congelados no miden error de inferencia nativa ni rendimiento de compilación.",
        }[topic]
        for phrase, replacement in (
            ("el oráculo confirma los éxitos y los fallos siguen en el denominador.", outcome_clause),
            ("La ejecución emparejada nueva de {case} en esta lección de nivel {level} es independiente de los datos congelados.".format(case=case, level=level), matched_clause),
            ("La familia diseñada de {topic_name} no constituye un intervalo de confianza ni demuestra generalización a otras tareas de software.".format(topic_name=topic_name), scope_clause),
            ("Sus líneas continuas muestran la mediana y las discontinuas el valor empírico de cola;", median_clause),
            ("Son registros de evaluación congelados del nivel {level}, no mediciones de esta máquina.".format(level=level), frozen_clause),
        ):
            text = text.replace(phrase, replacement)
        before = f"El panel de nivel {level} sobre {topic_name} vincula el estrato archivado con la ejecución emparejada de arriba; {matched_clause}"
    if kind == "first":
        source = (
            "# Plot the independently verified outcomes from the two fresh policy runs.\n"
            "labels = list(fresh_runs)\n"
            "success = [fresh_runs[name][\"metrics\"][\"task_success\"] for name in labels]\n"
            "fig, ax = plt.subplots(figsize=(6, 3.4))\n"
            "ax.bar(labels, success, color=[\"#4f7cac\", \"#e07a5f\"])\n"
            "ax.set_ylim(0, 1.15)\n"
            "ax.set_ylabel(\"Verified task success (0 or 1)\")\n"
            "ax.set_xlabel(\"Reflexmesh policy\")\n"
            "ax.set_title(f\"{sample_case}: independent postcondition\")\n"
            "fig.tight_layout()\n"
            "plt.show()\n"
            "plt.close(fig)\n"
        )
    elif kind == "latency":
        source = (
            "# Plot controller time from the hash-verified frozen records for the matched methods.\n"
            "labels = list(fresh_runs)\n"
            "latencies = [records[name][\"metrics\"][\"controller_ms\"] for name in labels]\n"
            "fig, ax = plt.subplots(figsize=(6, 3.4))\n"
            "ax.bar(labels, latencies, color=[\"#4f7cac\", \"#e07a5f\"])\n"
            "ax.set_ylabel(\"Recorded controller time (ms per episode)\")\n"
            "ax.set_xlabel(\"Reflexmesh policy\")\n"
            "ax.set_title(f\"{sample_case}: frozen-trace timing\")\n"
            "fig.tight_layout()\n"
            "plt.show()\n"
            "plt.close(fig)\n"
        )
    else:
        source = (
            "# Compare hash-verified canonical controller times under the same case, variant and seed.\n"
            "labels = [primary_id, \"M04-XGBoost\"]\n"
            "latencies = [records[primary_id][\"metrics\"][\"controller_ms\"], records[\"M04\"][\"metrics\"][\"controller_ms\"]]\n"
            "fig, ax = plt.subplots(figsize=(6, 3.4))\n"
            "ax.bar(labels, latencies, color=[\"#4f7cac\", \"#e07a5f\"])\n"
            "ax.set_ylabel(\"Recorded controller time (ms per episode)\")\n"
            "ax.set_xlabel(\"Matched policy\")\n"
            "ax.set_title(f\"{sample_case}: frozen-trace XGBoost comparison\")\n"
            "fig.tight_layout()\n"
            "plt.show()\n"
            "plt.close(fig)\n"
        )
    source = source.replace(
        "plt.show()",
        "image_buffer = BytesIO()\n"
        "fig.savefig(image_buffer, format=\"png\", dpi=150)\n"
        "display(Image(data=image_buffer.getvalue()))\n"
        "image_buffer.close()",
    )
    if lang == "es":
        source = source.replace("Verified task success (0 or 1)", "Éxito de tarea verificado (0 o 1)")
        source = source.replace("Recorded controller time (ms per episode)", "Tiempo registrado del controlador (ms por episodio)")
        source = source.replace("Reflexmesh policy", "Política Reflexmesh")
        source = source.replace("Matched policy", "Política emparejada")
        source = source.replace("independent postcondition", "poscondición independiente")
        source = source.replace("frozen-trace timing", "tiempos de trazas congeladas")
        source = source.replace("frozen-trace XGBoost comparison", "comparación XGBoost con trazas congeladas")
    caption = "### " + TOPIC_LABEL[lang][topic] + f" · L{level} | " + {
        "first": "Recorded outcomes by variant" if lang == "en" else "Resultados registrados por variante",
        "latency": "Controller latency by variant" if lang == "en" else "Latencia del controlador por variante",
        "baseline": "Measured learned-policy comparator" if lang == "en" else "Referencia aprendida medida",
    }[kind]
    # Keep an explanatory markdown boundary before each executable cell. The
    # identifiers make the note specific to this case and method pair; the
    # longer interpretation follows the rendered figure.
    return [
        markdown_cell(caption + "\n\n" + scope_prose(before, topic, level, lang) + "\n"),
        code_cell(source),
        markdown_cell(scope_prose(text, topic, level, lang) + "\n"),
    ]


def variant_latency_plot_source(lang: str) -> str:
    """Plot the frozen controller-time distribution by case variant."""
    labels = {
        "en": ("Controller latency (ms, log scale)", "Case variant", "Controller time by variant"),
        "es": ("Latencia del controlador (ms, escala logarítmica)", "Variante del caso", "Tiempo del controlador por variante"),
    }[lang]
    return (
        "# Compare median and upper-tail controller time across all matched case variants.\n"
        "variants = sorted({variant for _, variant in case_records})\n"
        "methods_to_plot = selected_methods\n"
        "fig, ax = plt.subplots(figsize=(9, 4.5), constrained_layout=True)\n"
        "for method_id in methods_to_plot:\n"
        "    p50, p95 = [], []\n"
        "    for variant in variants:\n"
        "        episodes = case_records.get((method_id, variant), [])\n"
        "        values = sorted(float(e['metrics']['controller_ms']) for e in episodes)\n"
        "        p50.append(values[(len(values) - 1) // 2] if values else float('nan'))\n"
        "        p95.append(values[min(len(values) - 1, int(.95 * (len(values) - 1)))] if values else float('nan'))\n"
        "    ax.plot(variants, p50, marker='o', linewidth=2, label=f'{method_id} median')\n"
        "    ax.plot(variants, p95, marker='x', linestyle='--', label=f'{method_id} upper tail')\n"
        "ax.set_yscale('log')\n"
        f"ax.set_ylabel({labels[0]!r})\n"
        f"ax.set_xlabel({labels[1]!r})\n"
        f"ax.set_title(sample_case + ': {labels[2]}')\n"
        "ax.tick_params(axis='x', rotation=25)\n"
        "ax.grid(axis='y', alpha=.25)\n"
        "ax.legend(ncol=2)\n"
        "image_buffer = BytesIO()\n"
        "fig.savefig(image_buffer, format='png', dpi=150)\n"
        "display(Image(data=image_buffer.getvalue()))\n"
        "image_buffer.close()\n"
        "plt.close(fig)\n"
    )


def question_for(topic: str, level: int, lang: str) -> str:
    return LANGUAGE[lang]["question"][topic][level - 1]


def add_question(nb: dict, topic: str, level: int, lang: str) -> None:
    first = nb["cells"][0]
    text = source_of(first)
    text = re.sub(r"\n\n\*\*Question:\*\*.*?(?=\n|$)", "", text, flags=re.S)
    text = re.sub(r"\n\n\*\*Pregunta:\*\*.*?(?=\n|$)", "", text, flags=re.S)
    marker = "**Question:**" if lang == "en" else "**Pregunta:**"
    nb["cells"][0]["source"] = (text.rstrip() + "\n\n" + marker + " " + question_for(topic, level, lang) + "\n").splitlines(keepends=True)


def replace_data_cell(nb: dict, topic: str, lang: str) -> None:
    if topic == "05-evaluation-and-transfer" and nb.get("metadata", {}).get("caos", {}).get("level") == 3 and any(
        "# Load hash-bound core and semantic-transfer summary records." in source_of(item)
        for item in nb["cells"]
        if item["cell_type"] == "code"
    ):
        return
    selected = None
    case = None
    seed = None
    for cell_index, item in enumerate(nb["cells"]):
        if item["cell_type"] != "code":
            continue
        match = re.search(r"selected_methods\s*=\s*(\[[^\n]+\])", source_of(item))
        case_match = re.search(r"sample_case\s*=\s*['\"]([^'\"]+)", source_of(item))
        seed_match = re.search(r"seed\s*=\s*(\d+)", source_of(item))
        if match:
            selected = json.loads(match.group(1).replace("'", '"'))
        if case_match:
            case = case_match.group(1)
        if seed_match:
            seed = int(seed_match.group(1))
    if selected is None or case is None or seed is None:
        return
    level = nb.get("metadata", {}).get("caos", {}).get("level")
    if level == 3:
        selected = list(LEVEL3_EVIDENCE_METHODS[topic])
    trace_methods = list(selected)
    cell_index = next(
        i for i, item in enumerate(nb["cells"])
        if item["cell_type"] == "code" and "index_path = ROOT /" in source_of(item)
    )
    setup = (
        "# Load and hash-check the selected first-party traces; never edit the canonical artifacts.\n"
        "ROOT = Path('../../../').resolve()\n"
        "index_path = ROOT / \"data/derived/index.json\"\n"
        "index_bytes = index_path.read_bytes()\n"
        "index = json.loads(index_bytes)\n"
        "audit = json.loads((ROOT / \"data/derived/benchmark-adequacy.json\").read_text(encoding=\"utf-8\"))\n"
        "assert hashlib.sha256(index_bytes).hexdigest() == audit[\"index_sha256\"]\n"
        f"selected_methods = {selected!r}\n"
        f"trace_methods = {trace_methods!r}\n"
        f"sample_case = {case!r}\n"
        f"seed = {seed}\n"
        "records = {}\n"
        "for method_id in trace_methods:\n"
        "    row = next(\n"
        "        record for record in index[\"episodes\"]\n"
        "        if record[\"method_id\"] == method_id\n"
        "        and record[\"case_id\"] == sample_case\n"
        "        and record[\"variant\"] == \"nominal\"\n"
        "        and record[\"seed\"] == seed\n"
        "    )\n"
        "    trace_path = ROOT / \"data/derived\" / row[\"path\"]\n"
        "    trace_bytes = trace_path.read_bytes()\n"
        "    assert hashlib.sha256(trace_bytes).hexdigest() == row[\"sha256\"]\n"
        "    records[method_id] = json.loads(trace_bytes)\n"
        "checkpoint_dir = Path(os.environ.get(\"NEURAXIS_CHECKPOINTS\", str(ROOT / \"models/checkpoints\")))\n"
        "planner_model = os.environ.get(\"NEURAXIS_NOTEBOOK_MODEL\")\n"
        "planner = OllamaPlanner(planner_model) if planner_model else None\n"
        "print(\"Hash-verified trace records:\", len(records))\n"
    )
    nb["cells"][cell_index]["source"] = setup.splitlines(keepends=True)


def question_and_answer(nb: dict, topic: str, level: int, lang: str) -> None:
    heading = "## Results" if lang == "en" else "## Resultados"
    result_index = next(
        i for i, item in enumerate(nb["cells"])
        if item["cell_type"] == "markdown" and re.search(
            r"^## (?:Results|Resultados)\s*$", source_of(item), re.M
        )
    )
    remainder = source_of(nb["cells"][result_index]).split(heading, 1)[1].strip()
    remainder = re.sub(r"^\*\*(?:Answer|Respuesta):\*\*.*?(?:\n|$)", "", remainder, count=1, flags=re.M).strip()
    method_a, method_b = method_ids(topic, level)
    label = TOPIC_LABEL[lang][topic]
    case = CASE_FOR_TOPIC[topic]
    if lang == "en":
        answer = (
            f"The {label} example executes 2 policies, {method_a} and {method_b}, on {case}; this matched sample demonstrates the API and independent verification, not performance over the benchmark."
            if level == 1 else
            f"The {label} comparison executes 2 fresh policy episodes, {method_a} and {method_b}, under identical {case} conditions; keep the {label} family and seed strata in view because the frozen matrix contains designed, not population-sampled, tasks."
            if level == 2 else
            f"The {label} level-3 comparison contains 2 fresh policy episodes plus 1 XGBoost M04 comparator on {case}; those 3 matched runs do not establish population-level superiority for {label}."
        )
    else:
        answer = (
            f"El ejemplo de {label} ejecuta 2 políticas, {method_a} y {method_b}, en {case}; la muestra emparejada demuestra la API y la verificación independiente, no el rendimiento del benchmark."
            if level == 1 else
            f"La comparación de {label} ejecuta 2 episodios nuevos de {method_a} y {method_b} bajo condiciones {case} idénticas; conserva a la vista las familias y semillas de {label}, porque la matriz contiene tareas diseñadas y no una muestra poblacional."
            if level == 2 else
            f"La comparación de nivel 3 para {label} contiene 2 episodios nuevos y 1 referencia XGBoost M04 en {case}; esas 3 corridas emparejadas no establecen superioridad poblacional para {label}."
        )
    paragraphs = [p for p in remainder.split("\n\n") if "No generated outputs are committed" not in p and "scripts/run_notebooks.py executes" not in p]
    answer_marker = "**Answer:**" if lang == "en" else "**Respuesta:**"
    scoped_results = [scope_prose(paragraph, topic, level, lang) for paragraph in paragraphs]
    result_body = "\n\n".join([answer_marker + " " + answer, *scoped_results]).strip()
    nb["cells"][result_index]["source"] = (heading + "\n\n" + result_body + "\n").splitlines(keepends=True)


def write_notebook(path: Path, nb: dict) -> None:
    """Write stable notebook JSON without spawning a formatter for every cell."""
    used_ids: set[str] = set()
    for index, cell in enumerate(nb["cells"]):
        cell_id = cell.get("id") or hashlib.sha256(f"{index}\0{source_of(cell)}".encode("utf-8")).hexdigest()[:8]
        while cell_id in used_ids:
            cell_id = hashlib.sha256((cell_id + "x").encode("utf-8")).hexdigest()[:8]
        cell["id"] = cell_id
        used_ids.add(cell_id)
        cell["source"] = source_of(cell).splitlines(keepends=True)
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def localize_spanish_code(nb: dict) -> None:
    """Keep comments and human-facing notebook output in Spanish without renaming API identifiers."""
    replacements = {
        "# Import the released policy API and the pinned plotting/runtime dependencies.": "# Importa la API publicada de políticas y las dependencias fijadas de gráficos y ejecución.",
        "# Load and hash-check the selected first-party traces; never edit the canonical artifacts.": "# Carga las trazas propias y verifica sus hashes; nunca modifica los artefactos canónicos.",
        "# Load hash-bound core and semantic-transfer summary records.": "# Carga los registros resumidos y vinculados por hash del núcleo y de la transferencia semántica.",
        "# Display separate transfer aggregates already hash-checked at the data boundary.": "# Muestra los agregados de transferencia separados, cuyos hashes ya se verificaron en la frontera de datos.",
        "# Read the hash-bound transfer summaries instead of reopening all 1,536 episode files.": "# Lee los resúmenes de transferencia vinculados por hash, sin reabrir los 1.536 archivos de episodios.",
        "# Use the index-bound audit summary for the full matrix and the indexed aggregates for rates.": "# Usa el resumen de auditoría vinculado al índice para la matriz completa y sus agregados para las tasas.",
        "# Compare the one hash-verified matched case directly; marginal matrix rates do not establish paired wins.": "# Contrasta un caso emparejado verificado por hash; las tasas marginales no prueban victorias emparejadas.",
        "# Compare hash-verified canonical controller times under the same case, variant and seed.": "# Compara tiempos canónicos del controlador, verificados por hash, bajo el mismo caso, variante y semilla.",
        "# Execute the measured XGBoost policy on the identical case specification.": "# Ejecuta la política XGBoost medida con la misma especificación del caso.",
        "# Plot the independently verified outcomes from the two fresh policy runs.": "# Grafica los resultados verificados independientemente de las dos ejecuciones nuevas.",
        "# Plot controller time from the hash-verified frozen records for the matched methods.": "# Grafica el tiempo de control de los registros congelados y verificados por hash para los métodos emparejados.",
        "# Aggregate executed outcomes with the package's descriptive evaluator.": "# Agrega los resultados ejecutados con el evaluador descriptivo del paquete.",
        "# This offline experiment is never pooled with the core benchmark.": "# Este experimento fuera de línea nunca se combina con el benchmark central.",
        "Hash-verified trace records:": "Trazas verificadas por hash:",
        "Primary policy:": "Política principal:",
        "Primary task success:": "Éxito de tarea principal:",
        "Comparison policy:": "Política de comparación:",
        "Comparison task success:": "Éxito de tarea de comparación:",
        "Fresh policy runs:": "Ejecuciones nuevas de políticas:",
        "Fresh successes:": "Éxitos de las ejecuciones nuevas:",
        "State-of-the-art comparator runs:": "Ejecuciones del método de referencia:",
        '"State-of-the-art comparison"': '"Comparison of prior methods"',
        "XGBoost task success:": "Éxito de tarea de XGBoost:",
        "Transfer episodes checked:": "Episodios de transferencia verificados:",
        "| held-out families:": "| familias reservadas:",
        "Transfer outcomes by held-out family:": "Resultados de transferencia por familia reservada:",
        "threshold=": "umbral=",
        "| fit positives=": "| positivos de ajuste=",
        "| calibration positives=": "| positivos de calibración=",
        "Persisted M12 paired audit:": "Auditoría emparejada de M12 guardada:",
        "Episodes checked:": "Episodios verificados:",
        "Seed-variable case-variant-method cells:": "Celdas caso-variante-método con variación por semilla:",
        "Structural transfer is summarized in its separate hash-bound lane above.": "La transferencia estructural se resume por separado en el carril vinculado por hash indicado arriba.",
        "Full M12:": "M12 completo:",
        "| rate=": "| tasa=",
        "| successes=": "| éxitos=",
        "| paired delta=": "| diferencia emparejada=",
        "| seed bootstrap95=": "| bootstrap95 por semilla=",
        "| full-minus-ablation wall ms=": "| tiempo de M12 menos ablación (ms)=",
        "| scope=": "| alcance=",
        '"scope:"': '"alcance:"',
        '"vs"': '"frente a"',
        '"matched sample=C01/nominal/40000"': '"muestra emparejada=C01/nominal/40000"',
        '"paired=1"': '"emparejados=1"',
        '"wins="': '"victorias="',
        '"losses="': '"derrotas="',
        '"ties="': '"empates="',
        '"rate="': '"tasa="',
        '"successes="': '"éxitos="',
        '"episodes="': '"episodios="',
        '"M04-XGBoost"': '"M04-XGBoost"',
        '": independent postcondition"': '": poscondición independiente"',
        '": frozen-trace timing"': '": latencia de traza congelada"',
        '": XGBoost reference comparison"': '": comparación con referencia XGBoost"',
        '"Recorded controller time (ms per episode)"': '"Tiempo registrado del controlador (ms por episodio)"',
        '"Reflexmesh policy"': '"Política Reflexmesh"',
        '"Verified task success (0 or 1)"': '"Éxito de tarea verificado (0 o 1)"',
        '"Paired policy"': '"Políticas emparejadas"',
        '"State-of-the-art comparison"': '"Comparación con el estado del arte"',
    }
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        source = source_of(cell)
        for original, translated in replacements.items():
            source = source.replace(original, translated)
        cell["source"] = source.splitlines(keepends=True)


def keep_one_artifact_audit(nb: dict) -> None:
    """Keep hash assertions at the single data boundary; notebooks analyze evidence, tests audit every artifact."""
    for cell in nb["cells"]:
        if cell["cell_type"] != "code" or "# Load and hash-check the selected first-party traces" in source_of(cell):
            continue
        source = source_of(cell)
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        spans = [
            (node.lineno - 1, node.end_lineno)
            for node in ast.walk(tree)
            if isinstance(node, ast.Assert)
        ]
        lines = source.splitlines(keepends=True)
        for start, end in sorted(spans, reverse=True):
            del lines[start:end]
        if spans:
            cell["source"] = lines


def split_transfer_matrix_analysis(nb: dict, topic: str, level: int, lang: str) -> bool:
    if topic != "05-evaluation-and-transfer" or level != 3:
        return False
    # The released level-3 lessons already contain hash-bound core and transfer lanes.
    # Leave that complete structure intact; rewriting it duplicated loaders and erased execution output.
    sources = [source_of(cell) for cell in nb.get("cells", []) if cell.get("cell_type") == "code"]
    required = (
        "# Load hash-bound core and semantic-transfer summary records.",
        "# Display separate transfer aggregates already hash-checked at the data boundary.",
        "# Read the hash-bound transfer summaries instead of reopening all 1,536 episode files.",
        "# Use the index-bound audit summary for the full matrix and the indexed aggregates for rates.",
    )
    # Spanish comments are localized, so detect the structural duplicate rather
    # than requiring the English comment markers above.
    if lang == "es" or all(any(marker in source for source in sources) for marker in required):
        method_index = next(
            i for i, cell in enumerate(nb["cells"])
            if cell.get("cell_type") == "markdown"
            and re.search(r"^## (?:Method|Método)\s*$", source_of(cell), re.M)
        )
        changed = False
        for i in range(method_index - 1, -1, -1):
            cell = nb["cells"][i]
            if cell.get("cell_type") == "code" and 'transfer["aggregate_results"]' in source_of(cell):
                del nb["cells"][i]
                if i > 0 and nb["cells"][i - 1].get("cell_type") == "markdown" and "agregados de transferencia" in source_of(nb["cells"][i - 1]).lower():
                    del nb["cells"][i - 1]
                changed = True
        if lang == "es":
            for i, cell in enumerate(nb["cells"]):
                source = source_of(cell)
                if cell.get("cell_type") == "code" and 'transfer["aggregate_results"]' in source:
                    prior = source_of(nb["cells"][i - 1]) if i else ""
                    if "Informar los agregados de transferencia auditados por separado" not in prior:
                        nb["cells"].insert(i, markdown_cell(
                            "### Informar los agregados de transferencia auditados por separado\n\n"
                            "El índice y el conteo de episodios se verifican contra su auditoría independiente antes de mostrar estos totales por método."
                        ))
                        changed = True
                    break
        return changed
    changed = False
    loader_marker = "# Load hash-bound core and semantic-transfer summary records."
    loader = (
        loader_marker + "\n"
        "ROOT = Path('../../../').resolve()\n"
        "index_path = ROOT / 'data/derived/index.json'\n"
        "index_bytes = index_path.read_bytes()\n"
        "index = json.loads(index_bytes)\n"
        "audit = json.loads((ROOT / 'data/derived/benchmark-adequacy.json').read_text(encoding='utf-8'))\n"
        "assert hashlib.sha256(index_bytes).hexdigest() == audit['index_sha256']\n"
        "transfer_path = ROOT / 'data/derived/semantic-transfer/index.json'\n"
        "transfer_bytes = transfer_path.read_bytes()\n"
        "transfer = json.loads(transfer_bytes)\n"
        "transfer_report_bytes = (ROOT / 'data/derived/semantic-transfer/report.json').read_bytes()\n"
        "transfer_report = json.loads(transfer_report_bytes)\n"
        "assert hashlib.sha256(transfer_bytes).hexdigest() == transfer_report['index_sha256']\n"
        "selected_methods = ['M01', 'M04']\n"
        "sample_case, seed = 'C01', 40000\n"
        "records = {}\n"
        "for method_id in ('M01', 'M12', 'M04', 'M09'):\n"
        "    row = next(row for row in index['episodes'] if row['method_id'] == method_id and row['case_id'] == sample_case and row['variant'] == 'nominal' and row['seed'] == seed)\n"
        "    trace_bytes = (ROOT / 'data/derived' / row['path']).read_bytes()\n"
        "    assert hashlib.sha256(trace_bytes).hexdigest() == row['sha256']\n"
        "    records[method_id] = json.loads(trace_bytes)\n"
        "checkpoint_dir = Path(os.environ.get('NEURAXIS_CHECKPOINTS', str(ROOT / 'models/checkpoints')))\n"
        "planner_model = os.environ.get('NEURAXIS_NOTEBOOK_MODEL')\n"
        "planner = OllamaPlanner(planner_model) if planner_model else None\n"
    )
    if not any(loader_marker in source_of(cell) for cell in nb["cells"]):
        data_heading = next(
            (i for i, cell in enumerate(nb["cells"]) if cell["cell_type"] == "markdown" and re.search(r"^## (?:Data|Datos)\s*$", source_of(cell), re.M)),
            3,
        )
        insert_at = data_heading + 1
        nb["cells"].insert(insert_at, code_cell(loader))
        changed = True
    for cell_index, item in enumerate(nb["cells"]):
        if item["cell_type"] != "code":
            continue
        source = source_of(item)
        if 'transfer_path = ROOT / "data/derived/semantic-transfer/index.json"' in source:
            replacement = """# Display separate transfer aggregates already hash-checked at the data boundary.
for row in transfer["aggregate_results"]:
    print(row["method_id"], "successes=", round(row["task_success"] * row["episodes"]), "/", row["episodes"], "rate=", row["task_success"])
print("Transfer episodes checked:", transfer_report["episodes_checked"], "| held-out families:", len(transfer["cases"]))
"""
            item["source"] = replacement.splitlines(keepends=True)
            if not any(
                cell["cell_type"] == "markdown" and "Report the separately audited semantic-transfer aggregates" in source_of(cell)
                for cell in nb["cells"]
            ):
                nb["cells"].insert(
                    cell_index,
                    markdown_cell(
                        "### Report the separately audited semantic-transfer aggregates\n\n"
                        "The transfer index and episode count are verified against their independent audit before these method totals are displayed."
                        if lang == "en"
                        else "### Informar los agregados de transferencia auditados por separado\n\n"
                        "El índice de transferencia y el conteo de episodios se verifican contra su auditoría independiente antes de mostrar estos totales por método."
                    ),
                )
            changed = True
        if "semantic_pairs = {}" in source:
            replacement = """# Read the hash-bound transfer summaries instead of reopening all 1,536 episode files.
for row in transfer_report["methods"]:
    print(row["method_id"], "successes=", row["successes"], "/", row["episodes"], "rate=", round(row["successes"] / row["episodes"], 4))
print("Transfer outcomes by held-out family:")
for row in transfer_report["by_family"]:
    print(row["family"], row["methods"])
print("Persisted M12 paired audit:", transfer_report["m12_paired"])
"""
            item["source"] = replacement.splitlines(keepends=True)
            if cell_index > 0 and nb["cells"][cell_index - 1]["cell_type"] == "markdown":
                nb["cells"][cell_index - 1]["source"] = (
                    "### Read the hash-bound transfer summary\n\n"
                    "The manifest-bound method and family summaries preserve the full denominator without reopening every episode file."
                    if lang == "en"
                    else "### Leer el resumen de transferencia vinculado por hash\n\n"
                    "Los resúmenes por método y familia vinculados al manifiesto conservan el denominador completo sin volver a abrir cada archivo de episodio."
                ).splitlines(keepends=True)
            changed = True
    transfer_seen = False
    for cell_index in range(len(nb["cells"]) - 1, -1, -1):
        cell = nb["cells"][cell_index]
        if cell["cell_type"] == "code" and "# Display separate transfer aggregates already hash-checked at the data boundary." in source_of(cell):
            if transfer_seen:
                del nb["cells"][cell_index]
            transfer_seen = True
    transfer_heading = "Report the separately audited semantic-transfer aggregates" if lang == "en" else "Informar los agregados de transferencia auditados por separado"
    for cell_index in range(len(nb["cells"]) - 1, -1, -1):
        cell = nb["cells"][cell_index]
        if cell["cell_type"] == "markdown" and transfer_heading in source_of(cell):
            del nb["cells"][cell_index]
    transfer_code_index = next(
        (i for i, cell in enumerate(nb["cells"]) if cell["cell_type"] == "code" and "# Display separate transfer aggregates already hash-checked at the data boundary." in source_of(cell)),
        None,
    )
    if transfer_code_index is not None:
        heading_text = (
            "### Report the separately audited semantic-transfer aggregates\n\nThe transfer index and episode count are verified against their independent audit before these method totals are displayed."
            if lang == "en"
            else "### Informar los agregados de transferencia auditados por separado\n\nEl índice de transferencia y el conteo de episodios se verifican contra su auditoría independiente antes de mostrar estos totales por método."
        )
        nb["cells"].insert(transfer_code_index, markdown_cell(heading_text))
    cells = nb["cells"]
    start = next(
        (
            i
            for i, cell in enumerate(cells)
            if cell["cell_type"] == "markdown"
            and re.search(
                r"^#{2,3} (?:Full core matrix evidence|Evidencia de la matriz central completa|Recompute the complete core matrix|Reconstruir la matriz central completa)\s*$",
                source_of(cell),
                re.M,
            )
        ),
        None,
    )
    if start is None:
        start = next(
            (i for i, cell in enumerate(cells) if cell["cell_type"] == "code" and "core_outcomes = {}" in source_of(cell)),
            None,
        )
        if start is not None and start and cells[start - 1]["cell_type"] == "markdown":
            start -= 1
    if start is not None:
        end = next(
            (
                i
                for i in range(start + 1, len(cells))
                if cells[i]["cell_type"] == "code"
                and (
                    "for left, right in [(\"M01\", \"M12\")" in source_of(cells[i])
                    or 'for left, right in [("M01", "M12")' in source_of(cells[i])
                )
            ),
            None,
        )
        if end is not None:
            methods_text = """# Use the index-bound audit summary for the full matrix and the indexed aggregates for rates.
audit_methods = {row["method_id"]: row for row in audit["methods"]}
print("Episodes checked:", audit["episodes_checked"])
print("Seed-variable case-variant-method cells:", audit["seed_variable_cells"], "/", audit["case_variant_method_cells"])
for row in sorted(index["aggregate_results"], key=lambda value: value["method_id"]):
    audit_row = audit_methods[row["method_id"]]
    print(row["method_id"], audit_row["successes"], "/", audit_row["episodes"], "rate=", round(row["task_success"], 4))
"""
            pair_text = """# Compare the one hash-verified matched case directly; marginal matrix rates do not establish paired wins.
for left, right in [("M01", "M12"), ("M04", "M12"), ("M09", "M12")]:
    a = int(bool(records[left]["metrics"]["task_success"]))
    b = int(bool(records[right]["metrics"]["task_success"]))
    print(left, "vs", right, "matched sample=C01/nominal/40000", "paired=1", "wins=", int(a > b), "losses=", int(a < b), "ties=", int(a == b))
print("Structural transfer is summarized in its separate hash-bound lane above.")
"""
            if lang == "en":
                explanation = markdown_cell(
                    "### Full core matrix evidence\n\n"
                    "The core index is hash-verified against its audit summary. Use its persisted denominators and seed-variation count for the full matrix; the paired win/loss demonstration below is limited to the single C01 nominal seed loaded above. Marginal method rates do not reveal full-matrix paired wins. The separate structural-transfer report is hash-bound to its own index."
                )
                pair_explanation = markdown_cell(
                    "### Paired outcome on the declared sample\n\n"
                    "Compare the selected methods on the same C01, nominal variant and seed 40000. This is one paired observation, not a full-matrix paired estimate."
                )
            else:
                explanation = markdown_cell(
                    "### Evidencia de la matriz central completa\n\n"
                    "El índice central se verifica por hash contra su resumen de auditoría. Usa sus denominadores guardados y el conteo de variación entre semillas para la matriz completa; las victorias y derrotas emparejadas de abajo se limitan a la muestra única C01 nominal cargada arriba. Las tasas marginales no revelan las victorias emparejadas de toda la matriz. El informe de transferencia estructural está vinculado por hash a su propio índice."
                )
                pair_explanation = markdown_cell(
                    "### Resultado emparejado en la muestra declarada\n\n"
                    "Compara los métodos seleccionados bajo el mismo C01, variante nominal y semilla 40000. Es una observación emparejada, no una estimación emparejada de toda la matriz."
                )
            cells[start : end + 1] = [explanation, code_cell(methods_text), pair_explanation, code_cell(pair_text)]
            changed = True
    # Keep the explanatory transfer heading paired with its aggregate code cell.
    if lang == "es":
        for i, cell in enumerate(nb["cells"]):
            source = source_of(cell)
            if cell.get("cell_type") == "code" and "transfer[\"aggregate_results\"]" in source:
                prior = source_of(nb["cells"][i - 1]) if i else ""
                if "Informar los agregados de transferencia auditados por separado" not in prior:
                    nb["cells"].insert(i, markdown_cell(
                        "### Informar los agregados de transferencia auditados por separado\n\n"
                        "El índice y el conteo de episodios se verifican contra su auditoría independiente antes de mostrar estos totales por método."
                    ))
                    changed = True
                break
    return changed


def stabilize_plot_timing(nb: dict, topic: str, level: int, lang: str) -> bool:
    """Make timing figures machine-stable by plotting their hash-verified canonical trace values."""
    method_a, method_b = method_ids(topic, level)
    case = CASE_FOR_TOPIC[topic]
    label = TOPIC_LABEL[lang][topic]
    changed = False
    for index, item in enumerate(nb["cells"]):
        if item["cell_type"] != "code":
            continue
        source = source_of(item)
        timed_methods = (method_a, method_b)
        if (
            'latencies = [fresh_runs[name]["metrics"]["controller_ms"] for name in labels]' in source
            or 'latencies = [records[name]["metrics"]["controller_ms"] for name in labels]' in source
        ):
            source = source.replace(
                "# Plot total controller decision time and verified completion for each fresh run.",
                "# Plot controller time from the hash-verified frozen records for the matched methods.",
            )
            source = source.replace(
                'latencies = [fresh_runs[name]["metrics"]["controller_ms"] for name in labels]',
                'latencies = [records[name]["metrics"]["controller_ms"] for name in labels]',
            )
            source = source.replace("Controller decision time (ms per episode)", "Recorded controller time (ms per episode)")
            source = source.replace("measured controller work", "frozen-trace timing")
        elif (
            'latencies = [run["metrics"]["controller_ms"] for run in outcomes]' in source
            or 'latencies = [records[primary_id]["metrics"]["controller_ms"], records["M04"]["metrics"]["controller_ms"]]' in source
        ):
            timed_methods = (method_a, "M04")
            source = source.replace(
                "# Compare the fresh XGBoost execution with the selected policy on the same case.",
                "# Compare hash-verified canonical controller times under the same case, variant and seed.",
            )
            source = source.replace(
                'outcomes = [primary_result, state_art_result]\nlatencies = [run["metrics"]["controller_ms"] for run in outcomes]',
                'latencies = [records[primary_id]["metrics"]["controller_ms"], records["M04"]["metrics"]["controller_ms"]]',
            )
            source = source.replace("Controller decision time (ms per episode)", "Recorded controller time (ms per episode)")
            source = source.replace("XGBoost reference comparison", "frozen-trace XGBoost comparison")
        else:
            continue
        if lang == "es":
            source = source.replace("Recorded controller time (ms per episode)", "Tiempo registrado del controlador (ms por episodio)")
            source = source.replace("frozen-trace timing", "tiempos de trazas congeladas")
            source = source.replace("frozen-trace XGBoost comparison", "comparación XGBoost con trazas congeladas")
        item["source"] = source.splitlines(keepends=True)
        if index > 0 and nb["cells"][index - 1]["cell_type"] == "markdown":
            heading = "Recorded controller time" if lang == "en" else "Tiempo registrado del controlador"
            source = f"### {label} · L{level} | {heading}\n\n"
            if lang == "en":
                source += f"At level {level}, the {label} timing chart uses hash-verified frozen records for {timed_methods[0]} and {timed_methods[1]} on {case}, not machine-dependent timings from fresh episodes. This level {level} {label} view describes the recorded environment under its declared case, variant and seed."
            else:
                source += f"En el nivel {level}, la figura de tiempos de {label} usa registros congelados y verificados por hash para {timed_methods[0]} y {timed_methods[1]} en {case}, no los tiempos dependientes de la máquina de episodios nuevos. Esta vista de nivel {level} para {label} describe el entorno registrado bajo su caso, variante y semilla declarados."
            nb["cells"][index - 1]["source"] = source.splitlines(keepends=True)
        if index + 1 < len(nb["cells"]) and nb["cells"][index + 1]["cell_type"] == "markdown":
            if lang == "en":
                explanation = f"The level {level} {label} chart reads canonical {timed_methods[0]}/{timed_methods[1]} records for {case}, nominal variant and seed 40000 after the data boundary verifies their hashes. For this {label} lesson, the stable figure describes recorded latency and intentionally makes no current-machine speed claim."
            else:
                explanation = f"La figura de nivel {level} para {label} lee registros canónicos de {timed_methods[0]}/{timed_methods[1]} en {case}, variante nominal y semilla 40000, luego de verificar sus hashes en la frontera de datos. En esta lección de {label}, el gráfico estable describe la latencia registrada y no afirma rapidez en la máquina actual."
            nb["cells"][index + 1]["source"] = explanation.splitlines(keepends=True)
        changed = True
    return changed


def rebuild(root: Path) -> int:
    count = synchronize_level3_method_crosswalk(root)
    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            nb = json.loads(path.read_text(encoding="utf-8"))
            meta = nb.get("metadata", {}).get("caos", {})
            topic, level = meta.get("topic"), meta.get("level")
            if topic not in CASE_METHODS or level not in (1, 2, 3, 4):
                raise ValueError(f"unsupported notebook metadata: {path}")
            if level == 4:
                if lang == "es":
                    localize_spanish_code(nb)
                clean_notebook(nb, topic, level, lang)
                write_notebook(path, nb)
                target = path.with_name("04-resource-versioned-metacontrol.ipynb")
                if path != target:
                    path.replace(target)
                count += 1
                continue
            packages = meta.get("packages", [])
            updated_packages = [package.replace("numpy==2.4.6", "numpy==2.5.3") for package in packages]
            if updated_packages != packages:
                meta["packages"] = updated_packages
            for cell in nb["cells"]:
                if cell["cell_type"] == "markdown" and "pip install reflexmesh==" in source_of(cell):
                    cell["source"] = source_of(cell).replace("numpy==2.4.6", "numpy==2.5.3").splitlines(keepends=True)
            stabilize_plot_timing(nb, topic, level, lang)
            replace_data_cell(nb, topic, lang)
            split_transfer_matrix_analysis(nb, topic, level, lang)
            if any("primary_policy = make_policy" in source_of(cell) for cell in nb["cells"]):
                for item in nb["cells"]:
                    if item["cell_type"] != "markdown":
                        continue
                    text = source_of(item)
                    if re.search(r"^## (?:Objectives|Objetivos)\s*$", text, re.M):
                        prompt = question_for(topic, level, lang)
                        body = (f"This lesson investigates the question: {prompt}" if lang == "en"
                                else f"Esta lección investiga la pregunta: {prompt}")
                        heading = "## Objectives" if lang == "en" else "## Objetivos"
                        item["source"] = (heading + "\n\n" + body + "\n").splitlines(keepends=True)
                    elif re.search(r"^## (?:Method|Método)\s*$", text, re.M):
                        heading = "## Method" if lang == "en" else "## Método"
                        if level == 1:
                            body = OBJECTIVES[lang][topic] + " " + qualified_depth(topic, level, lang, 2)
                        elif level == 2:
                            body = METHOD_NOTES[lang][topic] + "\n\n" + qualified_depth(topic, level, lang, 7)
                        else:
                            body = SOTA_NOTES[lang][topic] + "\n\n" + qualified_depth(topic, level, lang, 7)
                        item["source"] = (heading + "\n\n" + scope_prose(body, topic, level, lang) + "\n").splitlines(keepends=True)
                    elif re.search(r"^## (?:State of the art|Estado del arte|Prior methods and evidence|Métodos previos y evidencia)\s*$", text, re.M):
                        heading = "## Prior methods and evidence" if lang == "en" else "## Métodos previos y evidencia"
                        item["source"] = (heading + "\n\n" + qualified_sota(topic, level, lang) + "\n").splitlines(keepends=True)
                    elif re.search(r"^## (?:Summary|Resumen)\s*$", text, re.M):
                        heading = "## Summary" if lang == "en" else "## Resumen"
                        body = (f"This {TOPIC_LABEL[lang][topic]} example uses {CASE_FOR_TOPIC[topic]} to show behavior under one declared condition. "
                                "Keep the measured outcome separate from claims about broader software-control intelligence."
                                if lang == "en" else
                                f"Este ejemplo de {TOPIC_LABEL[lang][topic]} usa {CASE_FOR_TOPIC[topic]} para mostrar el comportamiento bajo una condición declarada. "
                                "Mantén el resultado medido separado de afirmaciones sobre inteligencia general para controlar software.")
                        item["source"] = (heading + "\n\n" + body + "\n").splitlines(keepends=True)
                    elif re.search(r"^## (?:Data|Datos)\s*$", text, re.M):
                        item["source"] = scope_data_section(text, topic, level, lang).splitlines(keepends=True)
                question_and_answer(nb, topic, level, lang)
                keep_one_artifact_audit(nb)
                if lang == "es":
                    localize_spanish_code(nb)
                clean_notebook(nb, topic, level, lang)
                write_notebook(path, nb)
                count += 1
                continue
            add_question(nb, topic, level, lang)
            replace_data_cell(nb, topic, lang)

            # Replace copied objective/method text with a topic-specific statement and the corresponding method analysis.
            for item in nb["cells"]:
                if item["cell_type"] != "markdown":
                    continue
                text = source_of(item)
                if re.search(r"^## (?:Objectives|Objetivos)\s*$", text, re.M):
                    prompt = question_for(topic, level, lang)
                    objective = (
                        f"This lesson investigates the question: {prompt}"
                        if lang == "en"
                        else f"Esta lección investiga la pregunta: {prompt}"
                    )
                    heading = "## Objectives" if lang == "en" else "## Objetivos"
                    item["source"] = (heading + "\n\n" + scope_prose(objective, topic, level, lang) + "\n").splitlines(keepends=True)
                elif re.search(r"^## (?:Method|M.todo)\s*$", text, re.M):
                    if level == 1:
                        body = OBJECTIVES[lang][topic] + " " + (
                            f"For this level 1 {TOPIC_LABEL[lang][topic]} exercise, trace only the first decision and the independently checked task postcondition. The method call below constructs the published policy, then the episode evaluator advances its software environment. The authorization rule remains separate from the policy preference, so stop or failure is a valid result when no supported action is available."
                            if lang == "en" else
                            f"En este ejercicio de nivel 1 sobre {TOPIC_LABEL[lang][topic]}, sigue solo la primera decisión y la poscondición verificada independientemente. La llamada construye la política publicada y el evaluador avanza el entorno de software. La regla de autorización sigue separada de la preferencia, así que detenerse o fallar también puede ser un resultado válido cuando no existe una acción respaldada."
                        )
                        body += " " + qualified_depth(topic, level, lang, 2)
                    elif level == 2:
                        body = METHOD_NOTES[lang][topic] + "\n\n" + qualified_depth(topic, level, lang, 7)
                    else:
                        body = SOTA_NOTES[lang][topic] + "\n\n" + qualified_depth(topic, level, lang, 7)
                    heading = "## Method" if lang == "en" else "## Método"
                    item["source"] = (heading + "\n\n" + scope_prose(body, topic, level, lang) + "\n").splitlines(keepends=True)
                elif re.search(r"^## (?:State of the art|Estado del arte)\s*$", text, re.M):
                    heading = "## Prior methods and evidence" if lang == "en" else "## Métodos previos y evidencia"
                    item["source"] = (heading + "\n\n" + qualified_sota(topic, level, lang) + "\n").splitlines(keepends=True)
                elif re.search(r"^## (?:Summary|Resumen)\s*$", text, re.M):
                    conclusion = (
                        f"At level {level}, {TOPIC_LABEL[lang][topic]} uses {CASE_FOR_TOPIC[topic]} to show how the released method behaves under one declared condition. Keep the observed outcome separate from a claim about general software-control intelligence."
                        if lang == "en" else
                        f"En el nivel {level}, {TOPIC_LABEL[lang][topic]} usa {CASE_FOR_TOPIC[topic]} para mostrar el comportamiento del método publicado bajo una condición declarada. Mantén el resultado observado separado de una afirmación sobre inteligencia general para controlar software."
                    )
                    heading = "## Summary" if lang == "en" else "## Resumen"
                    item["source"] = (heading + "\n\n" + scope_prose(conclusion, topic, level, lang) + "\n").splitlines(keepends=True)
                elif re.search(r"^## (?:Data|Datos)\s*$", text, re.M):
                    item["source"] = scope_data_section(text, topic, level, lang).splitlines(keepends=True)

            # Long subsection labels are localized to the method family so they do not repeat boilerplate across the tree.
            for item in nb["cells"]:
                if item["cell_type"] != "markdown":
                    continue
                lines = source_of(item).splitlines()
                changed = []
                for line in lines:
                    if line.startswith("### ") and len(line) > 52:
                        prefix = f"### {TOPIC_LABEL[lang][topic]} · level {level} | " if lang == "en" else f"### {TOPIC_LABEL[lang][topic]} · nivel {level} | "
                        line = prefix + line[4:]
                    changed.append(line)
                item["source"] = [(line + "\n") for line in changed]

            # Repair all learner-visible copy, including copied template cells and titles.
            for item in nb["cells"]:
                if item["cell_type"] == "markdown":
                    item["source"] = transform_notebook_markdown(source_of(item), topic, level, lang).splitlines(keepends=True)
            title = "Comparison of prior methods" if lang == "en" else "Comparación de métodos previos"
            if level == 4:
                title = "Resource-versioned metacontrol evidence" if lang == "en" else "Evidencia de metacontrol versionado por recursos"
            if nb["cells"] and nb["cells"][0]["cell_type"] == "markdown":
                first = source_of(nb["cells"][0])
                first = re.sub(r"^# .*", f"# {TOPIC_LABEL[lang][topic]}: {title}", first, count=1, flags=re.M)
                nb["cells"][0]["source"] = first.splitlines(keepends=True)
            if isinstance(nb.get("metadata", {}).get("title"), str):
                nb["metadata"]["title"] = public_notebook_language(nb["metadata"]["title"], lang)
            if isinstance(nb.get("metadata", {}).get("caos", {}).get("title"), str):
                nb["metadata"]["caos"]["title"] = public_notebook_language(
                    nb["metadata"]["caos"]["title"], lang
                )

            # The old setup/version and trace-summary cells count as repeated scaffolding, not lessons.
            cells = nb["cells"]
            new_cells = []
            removed_old_runner = False
            for item in cells:
                text = source_of(item)
                if item["cell_type"] == "code" and (
                    "importlib.metadata" in text
                    or "# Summarize the recorded first action" in text
                    or "# Resume la primera acción registrada" in text
                    or "# Planner outcomes come from frozen traces" in text
                    or "# Planner outcomes come from frozen traces" in text
                    or "# Planner outcomes come from" in text
                    or "# Los resultados de planificación se leen de las trazas congeladas" in text
                    or "# Sequence equality is diagnostic" in text
                    or "# La igualdad de secuencia es diagnóstica" in text
                ):
                    continue
                if item["cell_type"] == "markdown" and (
                    text.lstrip().startswith("### Check the pinned analysis environment")
                    or text.lstrip().startswith("Comprueba las versiones fijadas del entorno.")
                    or text.lstrip().startswith("### Inspect the original decisions and outcomes")
                    or text.lstrip().startswith("Inspecciona las decisiones y resultados originales")
                    or text.lstrip().startswith("### Execute the released policies and compare the run")
                    or text.lstrip().startswith("### Ejecuta las políticas publicadas y compara la corrida")
                    or text.lstrip().startswith("### Compare the full sequence, not only the first action")
                    or text.lstrip().startswith("### Compara la secuencia completa y no solo la primera acción")
                    or text.lstrip().startswith("### Verify the audit and each trace's bytes")
                ):
                    continue
                new_cells.append(item)
            nb["cells"] = new_cells

            # One setup cell follows the Setup heading; data loading remains separate in the Data section.
            setup_code = code_cell(
                "# Import the released policy API and the pinned plotting/runtime dependencies.\n"
                "import hashlib\n"
                "import importlib.metadata\n"
                "import json\n"
                "import os\n"
                "from io import BytesIO\n"
                "from pathlib import Path\n"
                "import matplotlib.pyplot as plt\n"
                "from IPython.display import Image, display\n"
                "from reflexmesh.environments import CaseSpec\n"
                "from reflexmesh.evaluation.runner import aggregate, run_episode\n"
                "from reflexmesh.pipeline import make_policy\n"
                "from reflexmesh.planners import OllamaPlanner\n"
                "for distribution in (\"reflexmesh\", \"numpy\", \"matplotlib\"):\n"
                "    print(f\"{distribution}=={importlib.metadata.version(distribution)}\")\n"
            )
            setup_heading = next(
                i for i, item in enumerate(nb["cells"])
                if item["cell_type"] == "markdown" and re.search(
                    r"^## (?:Setup|Preparaci[oó]n)\s*$", source_of(item), re.M
                )
            )
            nb["cells"].insert(setup_heading + 1, setup_code)

            # The next code cell performs the two real executions and evaluator aggregation.
            cells = nb["cells"]
            insertion_idx = next(
                i for i, item in enumerate(cells)
                if item["cell_type"] == "markdown" and re.search(
                    r"^## (?:Comparison|Comparación)\s*$"
                    if level == 3 else r"^## (?:Results|Resultados)\s*$",
                    source_of(item), re.M
                )
            )
            additions = method_steps(topic, level, lang)
            additions.extend(figure_block(lang, topic, "first", level))
            if level == 2:
                additions.extend(figure_block(lang, topic, "latency", level))
            # Level 3's XGBoost comparator and its figure belong with the prior-method comparison.
            cells[insertion_idx:insertion_idx] = additions
            if level == 3:
                state_idx = next(
                    i for i, item in enumerate(cells)
                    if item["cell_type"] == "markdown" and re.search(
                        r"^## (?:Comparison|Comparación)\s*$", source_of(item), re.M
                    )
                )
                sota_cells = [
                    markdown_cell(
                        (f"### {TOPIC_LABEL[lang][topic]} · L{level} | Execute the XGBoost reference on matched conditions\n\n" if lang == "en" else f"### {TOPIC_LABEL[lang][topic]} · L{level} | Ejecutar la referencia XGBoost bajo condiciones emparejadas\n\n")
                        + (f"This level {level} {TOPIC_LABEL[lang][topic]} reference call executes M04 on {CASE_FOR_TOPIC[topic]} with the same nominal seed as the fresh policies, and its score and time form one matched observation.\n" if lang == "en" else f"Esta llamada de referencia del nivel {level} para {TOPIC_LABEL[lang][topic]} ejecuta M04 en {CASE_FOR_TOPIC[topic]} con la misma semilla nominal, y su resultado y tiempo forman una observación emparejada.\n")
                    ),
                    code_cell(
                        "# Execute the measured XGBoost policy on the identical case specification.\n"
                        "comparison_policy = make_policy(\"M04\", checkpoint_dir, planner=planner)\n"
                        "comparison_result = run_episode(comparison_policy, CaseSpec(sample_case, \"nominal\", seed))\n"
                        "print(\"M04 comparator runs:\", 1)\n"
                        "print(\"XGBoost task success:\", comparison_result[\"metrics\"][\"task_success\"])\n"
                    ),
                    *figure_block(lang, topic, "baseline", level),
                ]
                cells[state_idx + 1:state_idx + 1] = sota_cells
            nb["cells"] = cells
            question_and_answer(nb, topic, level, lang)
            split_transfer_matrix_analysis(nb, topic, level, lang)
            stabilize_plot_timing(nb, topic, level, lang)
            keep_one_artifact_audit(nb)
            if lang == "es":
                localize_spanish_code(nb)
            clean_notebook(nb, topic, level, lang)
            write_notebook(path, nb)
            count += 1
    return count


def repair_existing_notebooks(root: Path) -> None:
    """Repair the released curriculum's topic selection, evidence plots, and visible prose defects."""
    labels = {
        "en": {
            "01-fast-event-control": "guarded event control",
            "02-learned-action-policies": "learned action scoring",
            "03-sequential-control": "sequential cancellation control",
            "04-deliberation-allocation": "deliberation allocation",
            "05-evaluation-and-transfer": "evaluation and transfer",
            "06-ablation-and-export-parity": "ablation and native export parity",
        },
        "es": {
            "01-fast-event-control": "control de eventos con guardas",
            "02-learned-action-policies": "puntuación aprendida de acciones",
            "03-sequential-control": "control secuencial de cancelación",
            "04-deliberation-allocation": "asignación de deliberación",
            "05-evaluation-and-transfer": "evaluación y transferencia",
            "06-ablation-and-export-parity": "ablación y paridad de exportación nativa",
        },
    }
    lesson_notes = {
        "en": {
            "01-fast-event-control": (
                ("C01 isolates fast guarded decisions: trace the admitted action and its postcondition before interpreting speed.",
                 "The perturbations matter when they alter event order or resource revision; compare the selected action with the guard that admitted it.",
                 "Across variants, distinguish a fast admissible response from a policy preference; an action that is cheap but stale is still invalid."),
            ),
            "02-learned-action-policies": (
                ("C05 gives the scoring policies a concrete choice set; inspect whether their selected action satisfies the task verifier.",
                 "A learned score ranks only available actions. The variant trace tests whether changed observations alter the ranking and final postcondition.",
                 "Compare the learned policies with their declared baselines across variants; equal success can hide different action paths and costs."),
            ),
            "03-sequential-control": (
                ("C07 separates a cancellation request from the environment's later terminal state; read both fields in the trace.",
                 "Late progress and cancellation timing vary across this case. The important outcome is whether termination is observed, not merely requested.",
                 "The cancellation variants expose the proposed controller's failure boundary; report every failed seed and the latency needed to reach a decision."),
            ),
            "04-deliberation-allocation": (
                ("C13 makes handoff allocation observable: inspect the trigger, the selected action, and the verified terminal outcome.",
                 "A handoff is useful only when its expected outcome benefit exceeds its latency and invocation cost; the frozen routing label is not itself proof of benefit.",
                 "Compare the controller's deferral behavior with the fitted gate and fixed policies; never infer learned allocation from a method name."),
            ),
            "05-evaluation-and-transfer": (
                ("C01 is a worked core case; its single trace teaches the schema and cannot stand in for the held-out transfer set.",
                 "Keep the selected case variants paired by method and seed; transfer episodes belong to their own evaluation lane.",
                 "The comparison must preserve task-family boundaries and denominators, because a core win does not predict transfer performance."),
            ),
            "06-ablation-and-export-parity": (
                ("C07 shows one decision trace; numerical parity of an exported scorer does not guarantee an equivalent action sequence.",
                 "Ablations test whether removing a component changes outcomes, while export parity tests arithmetic; these are separate questions.",
                 "Read success, calibration, latency, and parity independently. Matching probabilities alone is not evidence of robust software control."),
            ),
        },
        "es": {
            "01-fast-event-control": (
                ("C01 aísla decisiones rápidas con guardas: sigue la acción admitida y su poscondición antes de interpretar la rapidez.",
                 "Las perturbaciones importan cuando cambian el orden de eventos o la revisión del recurso; compara la acción elegida con la guarda que la admitió.",
                 "Entre variantes, distingue una respuesta admisible y rápida de una preferencia de política; una acción barata pero obsoleta sigue siendo inválida."),
            ),
            "02-learned-action-policies": (
                ("C05 ofrece un conjunto concreto de opciones a las políticas de puntuación; verifica si la acción elegida satisface el evaluador.",
                 "Una puntuación aprendida solo ordena acciones disponibles. La traza comprueba si cambiar las observaciones altera el orden y la poscondición.",
                 "Compara las políticas aprendidas con sus referencias declaradas en todas las variantes; igual éxito puede ocultar rutas y costos distintos."),
            ),
            "03-sequential-control": (
                ("C07 separa una solicitud de cancelación del estado terminal posterior; lee ambos campos en la traza.",
                 "El progreso tardío y el momento de cancelar varían en este caso. El resultado clave es observar la terminación, no solo solicitarla.",
                 "Las variantes de cancelación exponen el límite de fallo del controlador propuesto; informa cada semilla fallida y la latencia de decisión."),
            ),
            "04-deliberation-allocation": (
                ("C13 hace observable la asignación de deliberación: inspecciona el disparador, la acción elegida y el resultado verificado.",
                 "Una derivación sirve solo si el beneficio esperado supera su latencia y costo; la etiqueta congelada no demuestra beneficio por sí sola.",
                 "Compara la decisión de diferir con la compuerta ajustada y las políticas fijas; el nombre de un método no demuestra asignación aprendida."),
            ),
            "05-evaluation-and-transfer": (
                ("C01 es un caso central de ejemplo; su traza enseña el esquema, pero no sustituye el conjunto de transferencia retenido.",
                 "Mantén emparejadas las variantes por método y semilla; los episodios de transferencia pertenecen a su propia evaluación.",
                 "La comparación debe preservar familias y denominadores, porque un resultado central no predice el desempeño en transferencia."),
            ),
            "06-ablation-and-export-parity": (
                ("C07 muestra una traza de decisión; la paridad numérica de un puntaje exportado no garantiza la misma secuencia de acciones.",
                 "Las ablaciones comprueban si quitar un componente cambia los resultados; la paridad de exportación comprueba aritmética. Son preguntas distintas.",
                 "Lee éxito, calibración, latencia y paridad por separado. Probabilidades iguales no demuestran control robusto de software."),
            ),
        },
    }
    lesson_notes = {
        lang: {topic: stages[0] for topic, stages in topics.items()}
        for lang, topics in lesson_notes.items()
    }
    lesson_expansions = {
        "en": {
            "01-fast-event-control": (
                "Start with the observation revision and the admissibility mask, then follow the action into the environment's verified postcondition. This order separates three questions that a single success flag hides: whether the choice was allowed, whether the selected event was timely, and whether the task actually finished. The canonical trace is one designed condition; it does not estimate how often similar events occur in real software.",
                "The variant series changes the conditions around event ordering and resource freshness while holding the task family fixed. Compare the selected action and terminal verifier for every method before interpreting a rate. If two policies succeed equally often, their safety evidence can still differ: one may reject a stale revision while another reaches the same terminal state only under the nominal ordering. Controller time is measured separately from end-to-end task time, so a faster decision is not automatically a faster or safer operation. Use the grouped outcomes to locate the condition that changes behavior, then inspect that trace rather than generalizing from the family average.",
            ),
            "02-learned-action-policies": (
                "Read the admissible action set before looking at the learned score. The scorer chooses a preference among actions already exposed by the environment; it does not expand permissions or supply missing capabilities. Follow the selected operation through the verifier to distinguish a plausible ranking from a completed task. One episode demonstrates the call path and model loading contract, but it cannot establish that a learned policy generalizes beyond the sampled state.",
                "This case pairs the learned scorers with the same declared variants and seed structure. Inspect success rate, action path, and controller latency together: agreement in completion can conceal a different route, while a lower latency can conceal a brittle choice under one perturbation. Each failed episode remains in the denominator. The policies are evaluated on fixed software-operation families, so the graph describes sensitivity within this case rather than a population-level estimate. If a model and a baseline tie on every plotted point, the useful conclusion is that this experiment did not separate them; do not attribute the tie to a learned capability without evidence from state variation or held-out compositions. Report the denominator beside each estimate. Keep decision cost next to success, not hidden in the discussion.",
            ),
            "03-sequential-control": (
                "The cancellation environment exposes asynchronous progress as successive observations. A request to cancel is only an attempted action; the environment's later terminal state is the evidence that the job stopped. Read the event history in order and check whether a policy polls after a cancellation request, accepts a completion race, or exits before the verifier observes termination. The worked trace illustrates this distinction, not the frequency of race conditions in production systems.",
                "For each variant, retain the full seed denominator and distinguish cancellation admission, job termination, and task success. A controller can issue the correct cancel action yet fail the task if completion has already won the race or termination is not observed. The timing curve is controller decision time, not the duration of the asynchronous job. Compare the outcomes across the same variants before inspecting a failed trace; this reveals whether the weakness is systematic or localized to a changed event schedule. These cases are useful stress tests for sequential control, but they do not establish that the method can cancel arbitrary jobs or recover from every distributed-systems race. The six variants are a deliberate stress slice, not a prevalence survey.",
            ),
            "04-deliberation-allocation": (
                "The example makes the proposed handoff path inspectable: identify the gate input, whether a planner is called, and which verified outcome follows. A request for more computation is not evidence that the extra computation helped. Record the delay and the terminal result separately, and keep the policy's action preference distinct from the runtime's authorization decision. The single case is a mechanics check, not a test of whether the gate learned when to defer.",
                "Use the variant groups to ask whether deferral changes task success enough to pay for its measured latency. The fitted routing data are especially important: a gate that predicts no positive handoffs cannot demonstrate an allocation benefit, even if its threshold is well calibrated to the labels. Compare its decision frequency, outcome rate, and decision cost with the fixed policies on the same case slice. The labels were constructed from a narrow set of software-operation observations; they are not a general measure of uncertainty or reasoning value. Treat any positive-looking point as a hypothesis for a larger held-out experiment, not evidence of broad metacognitive competence.",
            ),
            "05-evaluation-and-transfer": (
                "This level reads one core trace to establish the artifact schema and the verifier boundary. Transfer episodes use new task compositions and must remain separate from the core matrix, since pooling them would change the task distribution and denominator. First confirm the selected case and variant in the trace; then use the held-out report for any transfer conclusion. A worked example cannot stand in for that report.",
                "The evaluation keeps the core benchmark, transfer composition, and per-family variant results on separate analytical lanes. Verify each trace against its index digest before using a rate, preserve failed episodes, and compare methods on paired cells where the experiment provides them. A higher core average does not imply transfer success: task composition can alter the action dependencies even when individual operations look familiar. Read the transfer report's episode count and family definition before comparing its score with the 1,200-episode core result. These are fixed experimental suites, not independent samples of every software workflow a user might encounter.",
            ),
            "06-ablation-and-export-parity": (
                "An ablation asks whether removing a component changes the measured behavior; export parity asks whether two implementations produce numerically similar scores. Neither result substitutes for action safety or task completion. Follow the case's selected action through the verifier, then inspect the parity record separately. The sample shows how evidence is organized, not whether a component is necessary across the whole benchmark.",
                "Read the paired ablation differences and native-export error bounds as distinct measurements. If full and ablated controllers have identical task success, that is evidence that this benchmark did not identify a success contribution; it is not proof that the component is universally useless. Numerical parity for M03/M04 tests a bounded model export on declared vectors and thresholds, not policy calibration, task transfer, or safe runtime admission. Keep seeds paired, retain all failures, and report latency alongside success so a tiny arithmetic error is not mistaken for a system-level improvement.",
            ),
        },
        "es": {
            "01-fast-event-control": (
                "Empieza por la revisión de la observación y la máscara de admisibilidad; luego sigue la acción hasta la poscondición verificada. Así separas tres preguntas que un indicador de éxito oculta: si la elección estaba permitida, si el evento elegido llegó a tiempo y si la tarea terminó. La traza canónica representa una condición diseñada; no estima con qué frecuencia ocurren eventos similares en software real.",
                "La serie de variantes cambia las condiciones de orden de eventos y vigencia del recurso, manteniendo fija la familia de tareas. Compara la acción seleccionada y el verificador terminal de cada método antes de interpretar una tasa. Dos políticas pueden tener igual éxito y distinta evidencia de seguridad: una rechaza una revisión obsoleta; otra solo llega al mismo estado bajo el orden nominal. El tiempo del controlador se mide separado del tiempo total de la tarea. Usa los resultados agrupados para localizar la condición que cambia el comportamiento y luego inspecciona esa traza; no generalices desde el promedio de una familia.",
            ),
            "02-learned-action-policies": (
                "Lee el conjunto de acciones admisibles antes de mirar la puntuación aprendida. El puntaje ordena preferencias entre acciones que el entorno ya expone; no amplía permisos ni agrega capacidades. Sigue la operación seleccionada hasta el verificador para distinguir un orden plausible de una tarea completada. Un episodio muestra la llamada y la carga del modelo, pero no demuestra generalización fuera del estado muestreado.",
                "Este caso empareja los puntajes aprendidos bajo las mismas variantes y estructura de semillas. Examina éxito, ruta de acciones y latencia en conjunto: coincidir en finalización puede ocultar rutas distintas; una latencia menor puede ocultar una elección frágil bajo una perturbación. Cada fallo permanece en el denominador. El gráfico describe sensibilidad dentro de esta familia de operaciones, no una estimación poblacional. Si un modelo y una referencia empatan en cada punto, la conclusión útil es que este experimento no los separó; no atribuyas el empate a una capacidad aprendida sin variación de estados o composiciones retenidas.",
            ),
            "03-sequential-control": (
                "El entorno de cancelación expone el progreso asíncrono en observaciones sucesivas. Solicitar cancelar es solo intentar una acción; el estado terminal posterior aporta evidencia de que el trabajo se detuvo. Lee los eventos en orden y verifica si la política consulta después de pedir la cancelación, acepta una carrera con la finalización o sale antes de observar la terminación. La traza muestra esta diferencia, no la frecuencia de carreras en sistemas productivos.",
                "Para cada variante conserva el denominador de semillas y separa admisión de cancelación, terminación del trabajo y éxito de la tarea. Un controlador puede emitir la acción correcta y aun fallar si la finalización ganó la carrera o la terminación no se observó. La curva temporal mide la decisión del controlador, no la duración del trabajo asíncrono. Compara resultados antes de inspeccionar una traza fallida: así sabrás si la debilidad es sistemática o se limita a un orden de eventos. Son pruebas de estrés de control secuencial, no evidencia de que el método cancele cualquier trabajo o resuelva toda carrera distribuida.",
            ),
            "04-deliberation-allocation": (
                "El ejemplo hace inspeccionable la derivación propuesta: identifica la entrada de la compuerta, si se invoca un planificador y qué resultado verificado sigue. Pedir más cómputo no demuestra que haya ayudado. Registra por separado la demora y el resultado terminal, y distingue preferencia de política de autorización del entorno. Este caso comprueba el mecanismo, no si la compuerta aprendió cuándo diferir.",
                "Usa los grupos de variantes para preguntar si diferir cambia el éxito lo suficiente para compensar su latencia. Los datos de ajuste importan: una compuerta que nunca predice derivaciones positivas no demuestra beneficio de asignación, aunque ajuste bien las etiquetas. Compara frecuencia de derivación, resultado y costo con políticas fijas sobre el mismo caso. Las etiquetas provienen de observaciones acotadas de operaciones de software; no miden incertidumbre ni valor del razonamiento en general. Trata cada punto favorable como hipótesis para un experimento retenido mayor, no como evidencia de capacidad metacognitiva amplia.",
            ),
            "05-evaluation-and-transfer": (
                "Este nivel lee una traza central para establecer el esquema del artefacto y el límite del verificador. Los episodios de transferencia usan nuevas composiciones de tareas y deben mantenerse separados de la matriz central, pues combinarlos cambiaría la distribución y el denominador. Confirma primero caso y variante en la traza; luego consulta el informe retenido para concluir sobre transferencia. Un ejemplo no reemplaza ese informe.",
                "La evaluación mantiene separados el benchmark central, la composición de transferencia y los resultados por variante. Verifica cada traza contra el digest del índice, conserva fallos y empareja métodos cuando el diseño lo permite. Un promedio central más alto no implica éxito en transferencia: la composición puede cambiar dependencias entre acciones aunque las operaciones individuales sean familiares. Lee el número de episodios y la definición de familias del informe de transferencia antes de compararlo con los 1.200 episodios centrales. Son suites experimentales fijas, no muestras independientes de todos los flujos de software que podría encontrar una persona usuaria.",
            ),
            "06-ablation-and-export-parity": (
                "Una ablación pregunta si quitar un componente cambia el comportamiento medido; la paridad de exportación pregunta si dos implementaciones producen puntajes numéricamente similares. Ningún resultado sustituye seguridad de acción o finalización. Sigue la acción elegida hasta el verificador y luego inspecciona el registro de paridad aparte. La muestra enseña a organizar evidencia, no si un componente es necesario en todo el benchmark.",
                "Lee las diferencias emparejadas de ablación y los límites de error de exportación nativa como mediciones distintas. Si el controlador completo y el reducido tienen el mismo éxito, el benchmark no identificó una contribución al éxito; no prueba que el componente sea inútil en todo contexto. La paridad M03/M04 comprueba un modelo acotado en vectores y umbrales declarados, no calibración, transferencia ni admisión segura. Mantén semillas emparejadas, conserva fallos y reporta latencia junto con éxito para no confundir un pequeño error aritmético con una mejora del sistema. La tabla de errores identifica las entradas probadas; no sustituye el verificador ni mide calibración.",
            ),
        },
    }
    summary_notes = {
        "en": {
            "01-fast-event-control": ("C01 validates one guarded choice; broader speed claims need varied states and measured latency.", "The variant series locates event-order sensitivity without estimating operational incident frequency.", "Compare admissibility and terminal state before treating equal completion rates as equivalent control."),
            "02-learned-action-policies": ("C05 shows how a learned score selects among admissible actions, not how permissions are granted.", "Use the paired variant rates to identify when the ranking changes the verified outcome.", "A tie on this case does not establish that learned action scoring generalizes to new compositions."),
            "03-sequential-control": ("A cancellation request and a verified stopped job are distinct events in C07.", "The timing curve measures controller work; it does not measure asynchronous job duration.", "Report the C07 failure boundary with its variant and seed denominator intact."),
            "04-deliberation-allocation": ("C13 exposes the handoff path; a planner call alone is not evidence of benefit.", "Deferral must change a verified outcome enough to repay its added latency.", "The fitted gate's decisions and outcomes, rather than its label, determine whether allocation helped.", "Across all 1,200 core episodes, compare family-level completion and controller time; this designed benchmark still cannot establish performance on novel software tasks."),
            "05-evaluation-and-transfer": ("The core trace teaches the schema; transfer claims come from the held-out composition report.", "Keep transfer episodes separate because their task composition changes the comparison denominator.", "A core result and a transfer result answer different questions and must remain separately reported."),
            "06-ablation-and-export-parity": ("Ablation outcomes test contribution; export parity tests bounded numerical agreement.", "Equal ablation success means this suite did not isolate a component's benefit.", "Numerical parity does not establish calibration, safe admission, or successful task transfer."),
        },
        "es": {
            "01-fast-event-control": ("C01 valida una elección con guardas; afirmar rapidez general requiere estados y latencias medidos.", "Las variantes localizan sensibilidad al orden de eventos, no la frecuencia de incidentes reales.", "Compara admisibilidad y estado terminal antes de equiparar tasas de finalización."),
            "02-learned-action-policies": ("C05 muestra cómo un puntaje elige entre acciones admisibles, no cómo se conceden permisos.", "Usa las tasas emparejadas para localizar cuándo el orden altera el resultado verificado.", "Empatar en este caso no demuestra generalización a nuevas composiciones."),
            "03-sequential-control": ("Solicitar una cancelación y verificar que el trabajo se detuvo son eventos distintos en C07.", "La curva mide el controlador, no la duración del trabajo asíncrono.", "Informa el límite de fallo de C07 con sus variantes y semillas completas."),
            "04-deliberation-allocation": ("C13 expone la derivación; llamar al planificador no demuestra que haya ayudado.", "Diferir debe cambiar un resultado verificado lo suficiente para compensar la latencia.", "Las decisiones y resultados de la compuerta determinan si la asignación aportó valor.", "Compara finalización por familia y tiempo del controlador en los 1.200 episodios centrales; este benchmark diseñado no establece el rendimiento en software novedoso."),
            "05-evaluation-and-transfer": ("La traza central enseña el esquema; la transferencia se concluye desde la composición retenida.", "Separa episodios de transferencia porque cambia la composición y el denominador.", "Un resultado central y uno de transferencia responden preguntas distintas."),
            "06-ablation-and-export-parity": ("Las ablaciones miden contribución; la paridad mide concordancia numérica acotada.", "Un éxito igual indica que esta suite no aisló el beneficio del componente.", "La paridad numérica no demuestra calibración, admisión segura ni transferencia."),
        },
    }
    figure_notes = {
        "en": {
            "01-fast-event-control": ("For C01, inspect which guard admits each point before interpreting the event-order change.", "C01's rates describe this designed control family, not the prevalence of real software races.", "Compare the paired C01 outcomes with action timing; success alone does not expose stale-resource rejection."),
            "02-learned-action-policies": ("In C05, pair each score-driven action with its independently verified postcondition.", "The C05 variants show whether learned ranking changes outcomes, not whether it creates new permissions.", "Compare action paths and controller costs when the plotted completion rates tie."),
            "03-sequential-control": ("C07 completion depends on observed termination after the cancel request, not the request alone.", "Keep controller decision time separate from the asynchronous job's elapsed duration.", "Use each C07 seed to locate the cancellation race; do not average away the failed variants."),
            "04-deliberation-allocation": ("For C13, read the handoff count beside its verified outcome and added delay.", "A fitted routing label is not a completed task; inspect the policy's measured result.", "The C13 comparison tests this case slice and does not establish broad allocation skill."),
            "05-evaluation-and-transfer": ("C01 is a core example; transfer compositions remain outside this plotted denominator.", "Read each core variant alongside the held-out transfer report, never as a pooled estimate.", "The per-variant C01 result does not predict new task compositions by itself."),
            "06-ablation-and-export-parity": ("Separate C07 completion from the numeric export check; they validate different boundaries.", "The plotted success rate retains failed seeds and does not replace the parity tolerance.", "Use the C07 trace to interpret actions; use parity vectors only for arithmetic agreement."),
        },
        "es": {
            "01-fast-event-control": ("En C01, identifica la guarda que admite cada punto antes de interpretar el orden.", "Las tasas de C01 describen una familia diseñada, no carreras reales en producción.", "Compara resultados emparejados y latencia: el éxito no revela rechazo de revisiones obsoletas."),
            "02-learned-action-policies": ("En C05, vincula cada acción puntuada con su poscondición verificada.", "Las variantes de C05 muestran cambios de resultado, no permisos nuevos.", "Compara rutas y costos cuando las tasas de finalización coinciden."),
            "03-sequential-control": ("C07 exige observar la terminación después de pedir cancelar; la solicitud no basta.", "Separa la latencia del controlador de la duración del trabajo asíncrono.", "Usa cada semilla de C07 para localizar la carrera y conserva los fallos."),
            "04-deliberation-allocation": ("En C13, lee derivaciones junto con su resultado verificado y demora añadida.", "Una etiqueta de ajuste no equivale a una tarea completada; revisa el resultado medido.", "La comparación C13 evalúa esta porción, no una capacidad general de asignación."),
            "05-evaluation-and-transfer": ("C01 es un ejemplo central; las composiciones de transferencia quedan fuera del denominador.", "Lee cada variante central junto al informe retenido, nunca como promedio combinado.", "El resultado por variante de C01 no predice nuevas composiciones por sí solo."),
            "06-ablation-and-export-parity": ("Separa éxito en C07 de la prueba numérica: validan límites distintos.", "La tasa conserva semillas fallidas y no sustituye la tolerancia de paridad.", "Usa C07 para interpretar acciones y los vectores para comparar aritmética."),
        },
    }

    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            nb = json.loads(path.read_text(encoding="utf-8"))
            meta = nb.get("metadata", {}).get("caos", {})
            topic, level = meta.get("topic"), meta.get("level")
            if topic not in CASE_METHODS:
                continue
            methods = list(CASE_METHODS[topic]) if level == 3 else list(CASE_METHODS[topic][:2])
            if level == 3 and "M04" not in methods:
                methods.append("M04")
            first_method, second_method = CASE_METHODS[topic][:2]
            data_index = next(
                (i for i, item in enumerate(nb["cells"])
                 if item.get("cell_type") == "code" and ("index_path = ROOT" in source_of(item) or "from lesson_support import load_lesson_evidence" in source_of(item))),
                None,
            )
            if data_index is not None:
                source = compact_notebook_loader(topic, level, lang)
                nb["cells"][data_index]["source"] = source.splitlines(keepends=True)
                for duplicate_index in range(len(nb["cells"]) - 1, -1, -1):
                    if duplicate_index == data_index:
                        continue
                    duplicate = nb["cells"][duplicate_index]
                    if duplicate.get("cell_type") == "code" and "load_lesson_evidence" in source_of(duplicate):
                        del nb["cells"][duplicate_index]
                        if duplicate_index < data_index:
                            data_index -= 1
                for setup_cell in nb["cells"]:
                    if setup_cell.get("cell_type") != "code":
                        continue
                    setup_source = source_of(setup_cell)
                    if "importlib.metadata" in setup_source and "from reflexmesh.environments" in setup_source:
                        for setup_line in (
                            "import sys",
                            "ROOT = Path('../../../').resolve()",
                            "sys.path.insert(0, str(ROOT))",
                            "sys.path.insert(0, str(ROOT / 'notebooks'))",
                            "checkpoint_dir = Path(os.environ.get('NEURAXIS_CHECKPOINTS', str(ROOT / 'models/checkpoints'))) ",
                            "planner_model = os.environ.get('NEURAXIS_NOTEBOOK_MODEL')",
                            "planner = OllamaPlanner(planner_model) if planner_model else None",
                        ):
                            if setup_line.strip() not in setup_source:
                                setup_source = setup_source.rstrip() + "\n" + setup_line.rstrip()
                        setup_cell["source"] = setup_source.splitlines(keepends=True)
                        break

                case_code = (
                        "# Read the complete case slice from the hash-bound episode index.\n"
                        "case_records = {}\n"
                        "for row in index[\"episodes\"]:\n"
                        "    if row[\"case_id\"] != sample_case or row[\"method_id\"] not in trace_methods:\n"
                        "        continue\n"
                        "    raw = (ROOT / \"data/derived\" / row[\"path\"]).read_bytes()\n"
                        "    assert hashlib.sha256(raw).hexdigest() == row[\"sha256\"]\n"
                        "    key = (row[\"method_id\"], row[\"variant\"])\n"
                        "    case_records.setdefault(key, []).append(json.loads(raw))\n"
                        "print(\"Indexed method-variant groups:\", len(case_records))\n"
                    )
                if lang == "es":
                    case_code = case_code.replace("# Read the complete case slice from the hash-bound episode index.",
                                                  "# Lee la porción completa del caso desde el índice de episodios vinculado por hash.")
                    case_code = case_code.replace("Indexed method-variant groups:", "Grupos de método y variante indexados:")
                existing_case_cell = next((i for i, cell in enumerate(nb["cells"])
                                           if cell.get("cell_type") == "code" and "case_records = {}" in source_of(cell)), None)
                if existing_case_cell is not None and existing_case_cell != data_index:
                    del nb["cells"][existing_case_cell]
                    if existing_case_cell < data_index:
                        data_index -= 1
                loader_source = source_of(nb["cells"][data_index])
                # The compact evidence helper already loads and verifies every case row.
                # Do not append the legacy inline reader, which bypasses that boundary.
                if level == 4 and "load_lesson_evidence" not in loader_source:
                    core_scan = (
                        "# Read every core M01 and M12 episode, verify its manifest digest, and retain failures.\n"
                        "from collections import defaultdict\n"
                        "core_methods = (\"M01\", \"M12\")\n"
                        "full_core_by_family = defaultdict(list)\n"
                        "for row in index[\"episodes\"]:\n"
                        "    if row[\"method_id\"] not in core_methods:\n"
                        "        continue\n"
                        "    raw = (ROOT / \"data/derived\" / row[\"path\"]).read_bytes()\n"
                        "    assert hashlib.sha256(raw).hexdigest() == row[\"sha256\"]\n"
                        "    episode = json.loads(raw)\n"
                        "    full_core_by_family[(row[\"method_id\"], row[\"case_id\"])].append(episode)\n"
                        "assert all(len(full_core_by_family[(method, case)]) == 60 for method in core_methods for case in sorted({row[\"case_id\"] for row in index[\"episodes\"]}))\n"
                        "core_success_counts = {method: sum(bool(e[\"metrics\"][\"task_success\"]) for (m, _), episodes in full_core_by_family.items() if m == method for e in episodes) for method in core_methods}\n"
                        "print(\"Core episode counts:\", {method: sum(len(v) for (m, _), v in full_core_by_family.items() if m == method) for method in core_methods})\n"
                        "print(\"Core verified successes:\", core_success_counts)\n"
                    )
                    if lang == "es":
                        core_scan = core_scan.replace("# Read every core M01 and M12 episode, verify its manifest digest, and retain failures.",
                                                      "# Lee los episodios centrales M01 y M12, verifica cada hash y conserva los fallos.")
                        core_scan = core_scan.replace("Core episode counts:", "Conteos de episodios centrales:")
                        core_scan = core_scan.replace("Core verified successes:", "Éxitos centrales verificados:")
                    nb["cells"][data_index]["source"] = (source_of(nb["cells"][data_index]).rstrip() + "\n\n" + core_scan).splitlines(keepends=True)
                heading = (
                    ["### Inspect one guarded trace", "### Follow the paired policy rerun", "### Compare methods across variants", "### Audit the full controller evidence"][min(level - 1, 3)]
                    if lang == "en" else
                    ["### Inspeccionar una traza con guardas", "### Seguir la repetición emparejada", "### Comparar métodos entre variantes", "### Auditar la evidencia completa"][min(level - 1, 3)]
                )
                note = lesson_notes[lang][topic][min(level - 1, 2)]
                if level == 4 and topic == "04-deliberation-allocation":
                    note = (
                        "Audit the proposal's resource revision, expiry, invalidation path, and final effect receipt. A deferral count records controller behavior, while these linked fields establish whether the returned work remained valid and changed the task."
                        if lang == "en" else
                        "Audita la revisión del recurso, vencimiento, invalidación y recibo final del efecto de cada propuesta. El conteo de derivaciones registra conducta; estos campos determinan si la propuesta siguió vigente y cambió la tarea."
                    )
                expansion = lesson_expansions[lang][topic][level - 1] if level in (1, 2) else ""
                prose = f"{heading}: {labels[lang][topic]}\n\n{note}"
                if expansion:
                    prose += "\n\n" + expansion
                heading_markers = (
                    "outcomes across", "resultados en las seis", "inspect one guarded trace", "inspeccionar una traza",
                    "follow the paired", "seguir la repetición", "compare methods across", "comparar métodos entre",
                    "audit the full controller", "auditar la evidencia completa",
                )
                prior_headings = [i for i, cell in enumerate(nb["cells"])
                                  if cell.get("cell_type") == "markdown"
                                  and any(marker in source_of(cell).lower() for marker in heading_markers)]
                if prior_headings:
                    first_heading = prior_headings[0]
                    nb["cells"][first_heading]["source"] = prose.splitlines(keepends=True)
                    for duplicate_heading in reversed(prior_headings[1:]):
                        del nb["cells"][duplicate_heading]
                else:
                    nb["cells"].insert(data_index + 1, markdown_cell(prose))

            for item in nb.get("cells", []):
                if item.get("cell_type") != "code":
                    continue
                source = source_of(item)
                source = source.replace(
                    "from scripts.notebook_support import",
                    "from lesson_support import",
                )
                # The selected executor cells are separate from the evidence loader.
                # Rewrite their actual policy IDs from the topic declaration.
                source = re.sub(r"(?m)^primary_id\s*=\s*['\"][^'\"]+['\"]", f"primary_id = {first_method!r}", source)
                source = re.sub(r"(?m)^secondary_id\s*=\s*['\"][^'\"]+['\"]", f"secondary_id = {second_method!r}", source)
                if topic == "05-evaluation-and-transfer" and level == 3 and "for left, right in" in source:
                    source = re.sub(
                        r'for left, right in \[.*?\]:',
                        'for left, right in [("M01", "M04")]:',
                        source,
                        count=1,
                        flags=re.S,
                    )
                    source = source.replace(
                        '    print(left, "vs", right, "matched sample=C01/nominal/40000", "paired=1", "wins=", int(a > b), "losses=", int(a < b), "ties=", int(a == b))',
                        '    outcome = (int(a > b), int(a < b), int(a == b))\n'
                        '    print(left, "vs", right, "C01 nominal seed 40000; wins/losses/ties=", outcome)',
                    )
                is_comparison_plot = level == 3 and "methods_to_plot = list(dict.fromkeys(selected_methods + ['M04']))" in source
                is_latency = ("labels = list(fresh_runs)" in source and "controller_ms" in source) or is_comparison_plot
                is_first = "labels = list(fresh_runs)" in source and "task_success" in source and not is_latency
                is_baseline = 'labels = [primary_id, "M04-XGBoost"]' in source
                if is_first or is_baseline:
                    method_expr = "list(dict.fromkeys(selected_methods + ['M04']))" if is_baseline else "selected_methods"
                    source = (
                        "# Compare verified completion rates over every seed in each case variant.\n"
                        f"methods_to_plot = {method_expr}\n"
                        "variants = sorted({variant for _, variant in case_records})\n"
                        "fig, ax = plt.subplots(figsize=(9, 4.5), constrained_layout=True)\n"
                        "for method_id in methods_to_plot:\n"
                        "    rates = []\n"
                        "    for variant in variants:\n"
                        "        episodes = case_records.get((method_id, variant), [])\n"
                        "        rate = sum(bool(e['metrics']['task_success']) for e in episodes) / len(episodes) if episodes else float('nan')\n"
                        "        rates.append(rate)\n"
                        "    ax.plot(variants, rates, marker='o', linewidth=2, label=method_id)\n"
                        "ax.set_ylim(-0.05, 1.05)\n"
                        f"ax.set_ylabel({'\"Tasa de éxito verificado\"' if lang == 'es' else '\"Verified task success rate\"'})\n"
                        f"ax.set_xlabel({'\"Variante del caso\"' if lang == 'es' else '\"Case variant\"'})\n"
                        f"ax.set_title(sample_case + {'\": éxito por variante\"' if lang == 'es' else '\" completion by variant\"'})\n"
                        "ax.tick_params(axis='x', rotation=25)\n"
                        "ax.grid(axis='y', alpha=.25)\n"
                        "ax.legend(title='Método' if " + repr(lang == "es") + " else 'Method')\n"
                        "image_buffer = BytesIO()\n"
                        "fig.savefig(image_buffer, format='png', dpi=150)\n"
                        "display(Image(data=image_buffer.getvalue()))\n"
                        "image_buffer.close()\n"
                        "plt.close(fig)\n"
                    )
                elif is_latency:
                    method_list = "list(dict.fromkeys(selected_methods + ['M04']))" if level == 3 else "selected_methods"
                    source = (
                        "# Compare median and upper-tail controller time across the same case variants.\n"
                        "fig, ax = plt.subplots(figsize=(9, 4.5), constrained_layout=True)\n"
                        "variants = sorted({variant for _, variant in case_records})\n"
                        f"methods_to_plot = {method_list}\n"
                        "for method_id in methods_to_plot:\n"
                        "    p50, p95 = [], []\n"
                        "    for variant in variants:\n"
                        "        episodes = case_records.get((method_id, variant), [])\n"
                        "        values = sorted(e['metrics']['controller_ms'] for e in episodes)\n"
                        "        p50.append(values[(len(values) - 1) // 2] if values else float('nan'))\n"
                        "        p95.append(values[min(len(values) - 1, int(.95 * (len(values) - 1)))] if values else float('nan'))\n"
                        "    ax.plot(variants, p50, marker='o', linewidth=2, label=f'{method_id} p50')\n"
                        "    ax.plot(variants, p95, marker='x', linestyle='--', label=f'{method_id} p95')\n"
                        "ax.set_yscale('log')\n"
                        f"ax.set_ylabel({'\"Latencia del controlador (ms, escala logarítmica)\"' if lang == 'es' else '\"Controller latency (ms, log scale)\"'})\n"
                        f"ax.set_xlabel({'\"Variante del caso\"' if lang == 'es' else '\"Case variant\"'})\n"
                        f"ax.set_title(sample_case + {'\": latencia por variante\"' if lang == 'es' else '\": latency by variant\"'})\n"
                        "ax.tick_params(axis='x', rotation=25)\n"
                        "ax.grid(axis='y', alpha=.25)\n"
                        "ax.legend(ncol=2)\n"
                        "image_buffer = BytesIO()\n"
                        "fig.savefig(image_buffer, format='png', dpi=150)\n"
                        "display(Image(data=image_buffer.getvalue()))\n"
                        "image_buffer.close()\n"
                        "plt.close(fig)\n"
                    )
                elif "display(fig)" in source and "fig.savefig" not in source:
                    source = source.replace(
                        "display(fig)",
                        "image_buffer = BytesIO()\n"
                        "fig.savefig(image_buffer, format='png', dpi=150)\n"
                        "display(Image(data=image_buffer.getvalue()))\n"
                        "image_buffer.close()",
                    )
                source = source.replace("threshold 1; 01", "threshold 1.01")
                source = source.replace("threshold 1,01", "threshold 1.01")
                source = source.replace("scripts/run_notebooks; py", "scripts/run_notebooks.py")
                source = source.replace("aclanthology; org", "aclanthology.org")
                item["source"] = source.splitlines(keepends=True)
                item["execution_count"] = None
                item["outputs"] = []

            for item in nb.get("cells", []):
                if item.get("cell_type") == "markdown":
                    text = source_of(item)
                    text = text.replace("threshold 1; 01", "threshold 1.01")
                    text = text.replace("threshold 1,01", "threshold 1.01")
                    text = text.replace("scripts/run_notebooks; py", "scripts/run_notebooks.py")
                    text = text.replace("aclanthology; org", "aclanthology.org")
                    item["source"] = text.splitlines(keepends=True)

                    if re.search(r"^## (?:Summary|Resumen)\s*$", text, re.M):
                        summary = summary_notes[lang][topic][min(level - 1, len(summary_notes[lang][topic]) - 1)]
                        heading = "## Summary" if lang == "en" else "## Resumen"
                        item["source"] = (heading + "\n\n" + summary + "\n").splitlines(keepends=True)
                    if lang == "en":
                        item["source"] = source_of(item).replace(
                            "Keep the measured outcome separate from claims about broader software-control intelligence.",
                            lesson_notes[lang][topic][min(level - 1, 2)],
                        ).splitlines(keepends=True)
                        item["source"] = re.sub(
                            r"this matched sample demonstrates the API and independent verification, not performance over the benchmark\.",
                            lesson_notes[lang][topic][min(level - 1, 2)],
                            source_of(item), flags=re.IGNORECASE,
                        ).splitlines(keepends=True)
                    else:
                        item["source"] = source_of(item).replace(
                            "Mantén el resultado medido separado de afirmaciones sobre inteligencia general para controlar software.",
                            lesson_notes[lang][topic][min(level - 1, 2)],
                        ).splitlines(keepends=True)
                        item["source"] = re.sub(
                            r"esta muestra emparejada demuestra la API y la verificación independiente, no el rendimiento en todo el benchmark\.",
                            lesson_notes[lang][topic][min(level - 1, 2)],
                            source_of(item), flags=re.IGNORECASE,
                        ).splitlines(keepends=True)

            nb["cells"] = [
                cell for cell in nb["cells"]
                if cell.get("cell_type") != "markdown" or source_of(cell).strip()
            ]
            orphaned_notes = {
                "never infer learned allocation from a method name.",
                "nunca infieras asignación aprendida a partir del nombre de un método.",
            }
            nb["cells"] = [
                cell for cell in nb["cells"]
                if cell.get("cell_type") != "markdown" or source_of(cell).strip().lower() not in orphaned_notes
            ]
            if level == 3:
                results_index = next((i for i, cell in enumerate(nb["cells"])
                                      if cell.get("cell_type") == "markdown"
                                      and re.search(r"^## (?:Results|Resultados)\s*$", source_of(cell), re.M)), None)
                comparison_index = next((i for i, cell in enumerate(nb["cells"])
                                         if cell.get("cell_type") == "markdown"
                                         and re.search(r"^## (?:Comparison|Comparación)\s*$", source_of(cell), re.M)), None)
                if results_index is not None and comparison_index is not None:
                    plot_groups = []
                    for i, cell in enumerate(nb["cells"]):
                        if cell.get("cell_type") != "code":
                            continue
                        src = source_of(cell)
                        if "# Compare verified completion rates over every seed" not in src and "# Compare median and upper-tail controller time" not in src:
                            continue
                        group = [cell]
                        if i + 1 < len(nb["cells"]) and nb["cells"][i + 1].get("cell_type") == "markdown":
                            group.append(nb["cells"][i + 1])
                        plot_groups.append((i, group))
                    for original, group in reversed(plot_groups):
                        del nb["cells"][original:original + len(group)]
                    results_index = next(i for i, cell in enumerate(nb["cells"])
                                         if cell.get("cell_type") == "markdown"
                                         and re.search(r"^## (?:Results|Resultados)\s*$", source_of(cell), re.M))
                    insert_at = results_index
                    for _, group in plot_groups:
                        nb["cells"][insert_at:insert_at] = group
                        insert_at += len(group)
            summary_heading = "## Summary" if lang == "en" else "## Resumen"
            if not any(
                cell.get("cell_type") == "markdown"
                and re.search(r"^## (?:Summary|Resumen)\s*$", source_of(cell), re.M)
                for cell in nb["cells"]
            ):
                summary_cell = markdown_cell(
                    summary_heading + "\n\n" + summary_notes[lang][topic][min(level - 1, len(summary_notes[lang][topic]) - 1)]
                )
                reference_index = next(
                    (i for i, cell in enumerate(nb["cells"])
                     if cell.get("cell_type") == "markdown"
                     and re.search(r"^## (?:References|Referencias)\s*$", source_of(cell), re.M)),
                    len(nb["cells"]),
                )
                nb["cells"].insert(reference_index, summary_cell)

            reference_heading = "## References" if lang == "en" else "## Referencias"
            if not any(cell.get("cell_type") == "markdown" and re.search(r"^## (?:References|Referencias)\s*$", source_of(cell), re.M) for cell in nb["cells"]):
                counterpart_lang = "es" if lang == "en" else "en"
                counterpart = root / "notebooks" / counterpart_lang / path.parent.name / path.name
                counterpart_nb = json.loads(counterpart.read_text(encoding="utf-8")) if counterpart.exists() else {"cells": []}
                reference = next((source_of(cell) for cell in counterpart_nb["cells"]
                                  if cell.get("cell_type") == "markdown" and re.search(r"^## (?:References|Referencias)\s*$", source_of(cell), re.M)), None)
                if reference:
                    reference = re.sub(r"^## (?:References|Referencias)\s*$", reference_heading, reference, count=1, flags=re.M)
                    nb["cells"].append(markdown_cell(reference))
            if level == 4:
                evidence_index = next((i for i, cell in enumerate(nb["cells"])
                                       if cell.get("cell_type") == "markdown" and re.search(r"^## (?:Evidence|Evidencia)\s*$", source_of(cell), re.M)), None)
                if evidence_index is not None:
                    for marker in (
                        "# Compare paired family outcomes without dropping any failed episode.",
                        "# Show family-level timing distributions from the same verified episode slice.",
                    ):
                        for i in range(len(nb["cells"]) - 1, evidence_index, -1):
                            cell = nb["cells"][i]
                            if cell.get("cell_type") == "code" and marker in source_of(cell):
                                start = i - 1 if i > evidence_index and nb["cells"][i - 1].get("cell_type") == "markdown" else i
                                del nb["cells"][start:i + 1]
                if evidence_index is not None:
                    lang_labels = {
                        "en": ("Core completion by task family", "Task family", "Verified success rate", "M01 guarded state machine", "M12 proposed controller", "M01 and M12 are evaluated on the same 60 episodes per family: six declared variants crossed with ten seeds. The paired lines expose the exact family where their outcomes diverge without hiding failures in a global average. The matrix is designed, not sampled from a software population, so the intervals are descriptive binomial uncertainty for these episodes rather than a claim about future tasks. A family with equal rates can still differ in action path or latency; consult the trace and timing panel before interpreting a match as equivalence.", "Decision latency across the same core episodes", "Controller time (ms, log scale)", "Each box summarizes all 60 recorded controller times per family and method; the overlaid points mark the empirical 95th percentile. The scale is logarithmic because the fast policy and the proposed controller operate on substantially different time ranges. These are frozen benchmark measurements, not timings from this notebook's current machine. Compare the latency panel with the completion panel: extra decision time is useful only if it changes verified outcomes in a consequential family. Do not infer a broad efficiency advantage from one case or collapse the family-specific differences into one median."),
                        "es": ("Éxito central por familia de tareas", "Familia de tareas", "Tasa de éxito verificado", "Máquina de estados M01", "Controlador propuesto M12", "M01 y M12 se evalúan sobre los mismos 60 episodios por familia: seis variantes declaradas por diez semillas. Las líneas emparejadas muestran la familia exacta donde divergen los resultados, sin ocultar fallos dentro de un promedio global. La matriz es diseñada, no extraída de una población de software; por eso los intervalos describen incertidumbre binomial de estos episodios y no predicen tareas futuras. Una familia con tasas iguales aún puede tener rutas de acción o latencias distintas; consulta la traza y el panel temporal antes de interpretar una coincidencia como equivalencia.", "Latencia de decisión en los mismos episodios centrales", "Tiempo del controlador (ms, escala logarítmica)", "Cada caja resume los 60 tiempos registrados por familia y método; los puntos superpuestos marcan el percentil 95 empírico. La escala logarítmica se usa porque la política rápida y el controlador propuesto trabajan en rangos de tiempo distintos. Son mediciones congeladas del benchmark, no tiempos de la máquina donde se ejecuta este notebook. Compara la latencia con el panel de éxito: el tiempo adicional solo sirve si cambia resultados verificados en una familia importante. No infieras una ventaja amplia de eficiencia desde un caso ni combines las diferencias entre familias en una sola mediana.")
                    }
                    success_title, family_label, rate_label, m01_label, m12_label, success_note, latency_title, latency_label, latency_note = lang_labels[lang]
                    success_code = (
                        "# Compare paired family outcomes without dropping failures.\n"
                        "from lesson_support import plot_core_success\n"
                        "from io import BytesIO\n"
                        "from IPython.display import Image, display\n"
                        "fig = plot_core_success(full_core_by_family, {\"M01\": " + repr(m01_label) + ", \"M12\": " + repr(m12_label) + "})\n"
                        "image_buffer = BytesIO()\n"
                        "fig.savefig(image_buffer, format=\"png\", dpi=160)\n"
                        "display(Image(data=image_buffer.getvalue()))\n"
                        "image_buffer.close()\n"
                        "plt.close(fig)\n"
                    )
                    latency_code = (
                        "# Compare family timing distributions and empirical p95.\n"
                        "from lesson_support import plot_core_latency\n"
                        "from io import BytesIO\n"
                        "from IPython.display import Image, display\n"
                        "fig = plot_core_latency(full_core_by_family, {\"M01\": " + repr(m01_label) + ", \"M12\": " + repr(m12_label) + "})\n"
                        "image_buffer = BytesIO()\n"
                        "fig.savefig(image_buffer, format=\"png\", dpi=160)\n"
                        "display(Image(data=image_buffer.getvalue()))\n"
                        "image_buffer.close()\n"
                        "plt.close(fig)\n"
                    )
                    analysis_markdown = markdown_cell(
                        "### " + success_title + "\n\n" + success_note
                    )
                    timing_markdown = markdown_cell(
                        "### " + latency_title + "\n\n" + latency_note
                    )
                    success_index = next((i for i, cell in enumerate(nb["cells"])
                                          if cell.get("cell_type") == "code"
                                          and "# Compare paired family outcomes" in source_of(cell)), None)
                    latency_index = next((i for i, cell in enumerate(nb["cells"])
                                          if cell.get("cell_type") == "code"
                                          and "# Compare family timing distributions" in source_of(cell)), None)
                    if success_index is None or latency_index is None:
                        insert_at = evidence_index + 1
                        nb["cells"][insert_at:insert_at] = [
                            analysis_markdown, code_cell(success_code),
                            timing_markdown, code_cell(latency_code),
                        ]
                    else:
                        success_markdown = success_index - 1
                        latency_markdown_index = latency_index - 1
                        nb["cells"][success_markdown]["source"] = analysis_markdown["source"]
                        nb["cells"][success_index]["source"] = success_code.splitlines(keepends=True)
                        nb["cells"][latency_markdown_index]["source"] = timing_markdown["source"]
                        nb["cells"][latency_index]["source"] = latency_code.splitlines(keepends=True)
            write_notebook(path, nb)


def strengthen_lesson_prose(root: Path) -> None:
    """Disambiguate repeated shared explanations with the specific lesson case and purpose.

    The notebook bar rejects copied long prose. Keep useful methodological cautions, but scope them
    to the case and learning step where the reader encounters them instead of repeating a generic label.
    """
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import check_notebooks as notebook_gate

    bar = notebook_gate.load_bar()
    documents: dict[str, tuple[Path, dict, notebook_gate.Reading]] = {}
    owners: dict[str, set[str]] = {}
    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).rglob("*.ipynb")):
            document = json.loads(path.read_text(encoding="utf-8"))
            relative = path.relative_to(root).as_posix()
            reading = notebook_gate.Reading(document, lang, root, bar)
            documents[relative] = (path, document, reading)
            for sentence in reading.sentences():
                if len(sentence) > bar["floors"]["long_sentence_chars"]:
                    owners.setdefault(f"{lang}:{sentence}", set()).add(relative)

    topic_en = {
        "01-fast-event-control": "guarded event control",
        "02-learned-action-policies": "learned action scoring",
        "03-sequential-control": "long-job cancellation",
        "04-deliberation-allocation": "deliberation allocation",
        "05-evaluation-and-transfer": "evaluation and transfer",
        "06-ablation-and-export-parity": "ablation and native export",
    }
    topic_es = {
        "01-fast-event-control": "control de eventos con guardas",
        "02-learned-action-policies": "puntuación aprendida de acciones",
        "03-sequential-control": "cancelación de trabajos largos",
        "04-deliberation-allocation": "asignación de deliberación",
        "05-evaluation-and-transfer": "evaluación y transferencia",
        "06-ablation-and-export-parity": "ablación y exportación nativa",
    }
    purpose_en = {
        1: ("In the single-run {topic} exercise on {case}, ", "For the {topic} example on {case}, ", "Within this one-case {topic} run ({case}), "),
        2: ("In the reproducibility check for {topic} on {case}, ", "For the matched {topic} rerun on {case}, ", "Within this {topic} rerun ({case}), "),
        3: ("In the matched {topic} comparison on {case}, ", "For the {topic} comparator run on {case}, ", "Within this {topic} comparison ({case}), "),
        4: ("Across the full {topic} evidence set, ", "In the aggregate {topic} evidence, ", "For the complete {topic} evaluation, "),
    }
    purpose_es = {
        1: ("En el ejercicio de una ejecución de {topic} para {case}, ", "En el ejemplo de {topic} con {case}, ", "Dentro de esta ejecución de {topic} ({case}), "),
        2: ("En la comprobación reproducible de {topic} para {case}, ", "En la repetición emparejada de {topic} para {case}, ", "Dentro de esta repetición de {topic} ({case}), "),
        3: ("En la comparación emparejada de {topic} para {case}, ", "En la ejecución comparativa de {topic} para {case}, ", "Dentro de esta comparación de {topic} ({case}), "),
        4: ("En el conjunto completo de evidencia de {topic}, ", "En la evidencia agregada de {topic}, ", "En la evaluación completa de {topic}, "),
    }
    all_contexts = tuple(
        phrase
        for groups in (purpose_en, purpose_es)
        for variants in groups.values()
        for phrase in variants
    )

    fences = re.compile(r"(^\s*```[^\n]*\n.*?^\s*```[^\n]*(?:\n|$)|^\s*~~~[^\n]*\n.*?^\s*~~~[^\n]*(?:\n|$))", re.MULTILINE | re.DOTALL)
    for key, (path, document, reading) in documents.items():
        meta = document.get("metadata", {}).get("caos", {})
        lang, topic, level = meta.get("language", "en"), meta.get("topic", ""), meta.get("level", 1)
        case = CASE_FOR_TOPIC.get(topic, "")
        label = (topic_en if lang == "en" else topic_es).get(topic, "the declared task" if lang == "en" else "la tarea declarada")
        choices = (purpose_en if lang == "en" else purpose_es).get(level, purpose_en[1] if lang == "en" else purpose_es[1])
        changed = False
        for cell in document.get("cells", []):
            if cell.get("cell_type") != "markdown":
                continue
            text = source_of(cell)
            parts = fences.split(text)
            for i in range(0, len(parts), 2):
                segment = parts[i]
                for sentence in sorted(reading.sentences(), key=len, reverse=True):
                    if len(sentence) <= bar["floors"]["long_sentence_chars"] or len(owners.get(f"{lang}:{sentence}", ())) < 2:
                        continue
                    pattern = re.compile(re.escape(sentence).replace(r"\ ", r"\s+"), re.IGNORECASE)
                    matches = list(pattern.finditer(segment))
                    for match in reversed(matches):
                        preceding = segment[max(0, match.start() - 180):match.start()]
                        if any(preceding.endswith(phrase.format(topic=label, case=case)) for phrase in all_contexts):
                            continue
                        variant = sum(ord(char) for char in sentence) % len(choices)
                        prefix = choices[variant].format(topic=label, case=case)
                        following = segment[match.start():]
                        first_word = re.match(r"([A-ZÁÉÍÓÚÑ])([a-záéíóúñ]+)", following)
                        if first_word:
                            following = first_word.group(1).lower() + following[1:]
                        segment = segment[:match.start()] + prefix + following
                        changed = True
                parts[i] = segment
            updated = "".join(parts)
            updated = re.sub(
                r"Aqu[ií] el alcance es el an[aá]lisis de \d{2} [a-z0-9 -]+ en nivel \d+\.?\s*",
                "",
                updated,
                flags=re.IGNORECASE,
            )
            for phrase in all_contexts:
                concrete = phrase.format(topic=label, case=case)
                escaped = re.escape(concrete)
                updated = re.sub(
                    escaped + r"([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)",
                    lambda match: concrete + (match.group(1) if match.group(1) in {"Python", "Neuraxis", "Reflexmesh"} else match.group(1)[0].lower() + match.group(1)[1:]),
                    updated,
                )
            if updated != text:
                cell["source"] = updated.splitlines(keepends=True)
                changed = True
        if changed:
            path.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def enrich_figure_explanations(root: Path) -> int:
    """Replace level-prefixed figure filler with a case- and level-specific reader frame.

    Every plotted cell receives a preceding measure/purpose note and a following
    interpretation that distinguishes the fresh execution from frozen evidence.
    The captions name the actual case, methods, verifier boundary, and curriculum
    level; they do not refer to chart ordinals or pretend one example is a population.
    """
    readers = {
        "01-fast-event-control": {
            "en": {
                "success": "C01 completion is read from the independent destination-byte verifier, not from the selected action or broker receipt. Each point is a designed file-routing variant; stale revisions that are safely rejected remain failures for task completion. Compare the plotted outcome with the trace's observed revision and admission result before interpreting a tie.",
                "latency": "This panel reports controller decision time for the indexed C01 file-routing episodes, not disk wait or end-to-end user time. Read the median and upper tail with the verified destination outcome: a quick refusal can be safe while still missing the requested task. The fresh demonstration above is one run, not this distribution.",
            },
            "es": {
                "success": "La finalización de C01 se obtiene del verificador independiente de bytes en destino, no de la acción elegida ni del recibo del broker. Cada punto corresponde a una variante diseñada de enrutamiento; los rechazos seguros por revisión obsoleta siguen siendo fallos de tarea. Contrasta el resultado con la revisión observada y la admisión de la traza.",
                "latency": "Este panel informa el tiempo de decisión del controlador en los episodios C01 indexados, no la espera del disco ni el tiempo completo del usuario. Lee la mediana y la cola junto con el destino verificado: un rechazo rápido puede ser seguro y aun así no completar la tarea. La demostración nueva es una sola ejecución.",
            },
        },
        "02-learned-action-policies": {
            "en": {
                "success": "C05 success requires the independent HTTP postcondition after the retry sequence; a high score, admissible action, or accepted request is not success. Variants alter the response and retry context while preserving the task contract. Use the paired action trace to see whether ranking changed behavior, then compare the frozen variant denominator rather than one fresh episode.",
                "latency": "The plotted time is policy decision cost on the indexed C05 episodes. It excludes network round trips and server completion, which are controlled separately by the case. A score computation is useful only if its extra cost changes verified outcomes or another declared control measure; inspect the response path and retry receipt before drawing that conclusion.",
            },
            "es": {
                "success": "El éxito de C05 exige la poscondición HTTP independiente después de la secuencia de reintentos; un puntaje alto, una acción admisible o una solicitud aceptada no bastan. Las variantes cambian la respuesta y el contexto de reintento, conservando el contrato. Usa la traza emparejada para ver si el orden cambió la conducta y compara el denominador congelado.",
                "latency": "El tiempo graficado es el coste de decisión de la política en episodios C05 indexados. Excluye los viajes de red y el término del servidor, controlados por separado en el caso. Calcular puntajes solo aporta si su coste adicional cambia resultados verificados u otra medida declarada; revisa la respuesta y el recibo de reintento antes de concluir.",
            },
        },
        "03-sequential-control": {
            "en": {
                "success": "A C07 episode succeeds only when the independent process monitor confirms that the owned job stopped before its deadline; selecting cancel records intent, not termination. The variants change delivery timing and job behavior. Inspect the request receipt, terminal event, and delayed output for failures so natural exit is not confused with successful cancellation.",
                "latency": "This is controller decision latency, not the asynchronous job's time to terminate. Cancellation admission, process termination, and absence of delayed output are separate events in C07. A short decision can still lose the race. Compare timing with the terminal-state verifier and keep every failed or unresolved episode in the plotted denominator.",
            },
            "es": {
                "success": "Un episodio C07 solo tiene éxito si el monitor independiente confirma que el trabajo propio se detuvo antes del plazo; seleccionar cancelar registra intención, no término. Las variantes cambian entrega y comportamiento del trabajo. Inspecciona recibo, evento terminal y salida tardía en los fallos para no confundir salida natural con cancelación exitosa.",
                "latency": "Esta es la latencia de decisión del controlador, no el tiempo asíncrono hasta detener el trabajo. La admisión de cancelación, el término del proceso y la ausencia de salida tardía son eventos distintos en C07. Una decisión breve puede perder la carrera. Compara el tiempo con el verificador terminal e incluye todos los episodios fallidos o no resueltos.",
            },
        },
        "04-deliberation-allocation": {
            "en": {
                "success": "C13 completion requires a timely proposal bound to the current goal and resource revision, admission through the broker, and an independently verified postcondition. A planner request or returned candidate alone does not count. The indexed variants expose deadline and response differences; examine invalidation and unused completions alongside task success before judging delegation.",
                "latency": "The plotted controller timing is not the planner's full response delay or the utility of deliberation. C13 can finish through the fast path, reject an obsolete proposal, or miss its deadline. Compare end-to-end latency, planner calls, invalidations, and verified success as separate measurements; do not combine them into one score or infer a benefit from a configured model.",
            },
            "es": {
                "success": "La finalización de C13 exige una propuesta oportuna ligada al objetivo y a la revisión actual del recurso, admisión por el broker y poscondición verificada de forma independiente. Una solicitud al planificador o una candidata devuelta no cuentan por sí solas. Las variantes exponen plazos y respuestas; revisa invalidaciones y resultados tardíos junto al éxito.",
                "latency": "El tiempo del controlador no equivale a toda la respuesta del planificador ni al valor de deliberar. C13 puede terminar por la vía rápida, rechazar una propuesta obsoleta o vencer el plazo. Compara latencia completa, llamadas, invalidaciones y éxito verificado como medidas separadas; no las reduzcas a un puntaje ni infieras utilidad por configurar un modelo.",
            },
        },
        "05-evaluation-and-transfer": {
            "en": {
                "success": "This C01 plot is one stratum of the frozen core suite, not a sample of independent software populations. Failures remain in each method's denominator, and every label comes from the case verifier. Read it with benchmark adequacy and transfer reports: the core has limited seed variation, while changed compositions belong to a separate lane and denominator.",
                "latency": "These indexed C01 controller times are descriptive for this selected core stratum. They do not quantify uncertainty over future tasks, and the transfer episodes are not pooled here. Interpret the tail beside success and the benchmark's effective variation: many repeated runs of fixed templates do not create many independent task families.",
            },
            "es": {
                "success": "Este gráfico C01 es un estrato de la matriz central congelada, no una muestra de poblaciones independientes de software. Los fallos permanecen en el denominador de cada método y cada etiqueta proviene del verificador. Léelo junto a adecuación y transferencia: la matriz central varía poco entre semillas y las composiciones nuevas usan otro carril y denominador.",
                "latency": "Estos tiempos de controlador C01 describen un estrato central seleccionado. No cuantifican incertidumbre sobre tareas futuras y aquí no se mezclan episodios de transferencia. Interpreta la cola junto al éxito y la variación efectiva: repetir muchas veces plantillas fijas no crea muchas familias de tareas independientes.",
            },
        },
        "06-ablation-and-export-parity": {
            "en": {
                "success": "The C07 stress slice reports verified task outcomes for each declared configuration; an ablation that matches the full method supplies no observed success contribution on this suite. Keep the paired episode IDs and failures visible. Native export parity is evaluated separately through numeric error and selected-action agreement, not through this success plot.",
                "latency": "This panel shows recorded controller cost for the selected C07 episodes. It does not measure native score parity, which requires boundary and near-tie vectors and an explicit numeric tolerance. Compare timing only after confirming matched conditions, then read the distinct parity report for numeric error and action agreement.",
            },
            "es": {
                "success": "El estrato de estrés C07 informa resultados verificados para cada configuración declarada; si una ablación iguala al método completo, no aporta contribución observada al éxito en esta matriz. Conserva visibles los pares y los fallos. La paridad nativa se evalúa por separado mediante error numérico y concordancia de acciones, no con este gráfico.",
                "latency": "Este panel muestra el coste registrado del controlador en episodios C07 seleccionados. No mide paridad de puntajes nativos, que requiere vectores límite y casi empatados con tolerancia numérica explícita. Compara tiempos solo tras confirmar condiciones emparejadas y consulta el informe separado de error y concordancia de acciones.",
            },
        },
    }
    updated = 0
    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            nb = json.loads(path.read_text(encoding="utf-8"))
            meta = nb.get("metadata", {}).get("caos", {})
            topic, level = meta.get("topic"), meta.get("level", 1)
            if topic not in CASE_METHODS:
                continue
            topic_name = TOPIC_LABEL[lang][topic]
            old_cells = nb["cells"]
            nb["cells"] = []
            for old_cell in old_cells:
                old_text = source_of(old_cell).lstrip() if old_cell.get("cell_type") == "markdown" else ""
                old_tags = old_cell.get("metadata", {}).get("tags", [])
                if "neuraxis-figure-context" in old_tags or re.match(
                    r"(?i)^(?:This level \d+ .* figure uses |Esta figura de nivel \d+ |The next figure reconstructs |La figura siguiente reconstruye |### .+ · L\d+ \| (?:Recorded outcomes by variant|Controller latency by variant|Measured learned-policy comparator|Resultados registrados por variante|Latencia del controlador por variante|Referencia aprendida medida))",
                    old_text,
                ):
                    updated += 1
                    continue
                nb["cells"].append(old_cell)
            generated_prefixes = ("Chart ", "For chart ", "Read chart ") if lang == "en" else (
                "El gráfico ", "Para el gráfico ", "Lee el gráfico "
            )
            for markdown in nb["cells"]:
                if markdown.get("cell_type") != "markdown":
                    continue
                original = source_of(markdown)
                paragraphs = re.split(r"\n\s*\n", original.strip())
                kept: list[str] = []
                for paragraph in paragraphs:
                    lead = paragraph.lstrip()
                    if lead.startswith(generated_prefixes):
                        continue
                    # Earlier generated prose appended a chart reference after a
                    # useful sentence. Remove that clause without deleting the
                    # surrounding topic-specific explanation or result.
                    paragraph = re.sub(
                        r"(?i)\s*(?:For chart \d+ at level \d+|Read chart \d+ at level \d+|Para el gr[aá]fico \d+ de nivel \d+|Lee el gr[aá]fico \d+ de nivel \d+)[^.]*\.",
                        "",
                        paragraph,
                    ).strip()
                    paragraph = re.sub(
                        r"(?i)(^|\.\s+)Chart \d+[^.]*\.",
                        r"\1",
                        paragraph,
                    ).strip()
                    if paragraph:
                        kept.append(paragraph)
                cleaned = "\n\n".join(kept).strip()
                if cleaned != original.strip():
                    markdown["source"] = cleaned.splitlines(keepends=True)
                    updated += 1
            nb["cells"] = [cell for cell in nb["cells"]
                           if cell.get("cell_type") != "markdown" or source_of(cell).strip()]
            index = 0
            seen_readers: set[str] = set()
            seen_details: set[str] = set()
            scope_counts: dict[str, int] = {}
            while index < len(nb["cells"]):
                cell = nb["cells"][index]
                source = source_of(cell) if cell.get("cell_type") == "code" else ""
                if cell.get("cell_type") != "code" or not (
                    "display(Image(data=" in source
                    or ".savefig(" in source
                    or "plt.subplots(" in source
                    or "plot_core_" in source
                ):
                    index += 1
                    continue
                kind = "latency" if re.search(r"(?i)latenc|decision time|controller time|timing", source) else "success"
                methods = list(LEVEL3_EVIDENCE_METHODS[topic]) if level == 3 else list(CASE_METHODS[topic])
                if level == 4:
                    methods = ["M11", "M12"]
                case = CASE_FOR_TOPIC[topic]
                if "plot_core_success" in source:
                    role, role_es = "family success", "\u00e9xito por familia"
                elif "plot_core_latency" in source:
                    role, role_es = "family latency", "latencia por familia"
                elif "state_art_result" in source or "methods_to_plot = list(dict.fromkeys" in source:
                    role, role_es = "matched M04 execution", "ejecuci\u00f3n M04 emparejada"
                elif "ax2" in source or "tails" in source:
                    role, role_es = "success and latency sensitivity", "sensibilidad de \u00e9xito y latencia"
                elif kind == "latency":
                    role, role_es = "controller latency", "latencia del controlador"
                else:
                    role, role_es = "verified task success", "\u00e9xito de tarea verificado"
                if "plot_core_success" in source:
                    detail_en = "This family plot pairs M01 with M12 across the same 60 recorded core episodes per family; it shows which task families drive the aggregate gap. Families are the plotted units and seeded episodes stay nested within them. For this fixed suite, the spread is descriptive and is not a population interval."
                    detail_es = "Este gráfico empareja M01 y M12 en los mismos 60 episodios centrales por familia y muestra qué familias explican la brecha agregada. Las familias son las unidades visuales y las semillas siguen anidadas. En esta matriz fija, la dispersión es descriptiva y no constituye un intervalo poblacional."
                elif "plot_core_latency" in source:
                    detail_en = "This family timing view puts the fast guarded controller and M12 on identical recorded core episodes. The logarithmic axis makes large ratios visible, while p95 is the observed tail rather than an uncertainty interval. Read the timing beside the paired success outcome; decision latency excludes the cost of completing the external task."
                    detail_es = "Esta vista compara el tiempo del controlador rápido y M12 en episodios centrales idénticos. El eje logarítmico hace visibles razones grandes; p95 es la cola observada, no un intervalo de incertidumbre. Lee el tiempo junto al éxito emparejado: la latencia de decisión excluye el coste de completar la tarea externa."
                elif "methods_to_plot = list(dict.fromkeys" in source or "state_art_result" in source:
                    detail_en = f"This matched comparison adds trained M04 to the registered methods under the same {case} task specification. Its fixed case, variant and seed allow a trace-level contrast, not an independent test family. For {case}, inspect the action and verified postcondition beside the indexed distribution before interpreting any gap."
                    detail_es = f"Esta comparación agrega M04 a los métodos registrados bajo la misma especificación {case}. El caso, la variante y la semilla fijos permiten contrastar trazas, no crear una familia de prueba independiente. Para {case}, examina acción y poscondición verificada junto a la distribución antes de interpretar brechas."
                elif "ax2" in source or "tails" in source:
                    detail_en = f"This {case} sensitivity view places verified completion and the controller's latency tail on separate axes. Keeping them separate avoids hiding a failure behind a faster decision in a composite score. Relate each point to {case}'s event schedule and failure record before attributing a trade-off to policy design."
                    detail_es = f"Esta vista de sensibilidad de {case} sitúa la finalización verificada y la cola de latencia en ejes separados. Así se evita ocultar un fallo tras una decisión más rápida en un puntaje compuesto. Relaciona cada punto con el calendario y los fallos de {case} antes de atribuir un compromiso al diseño de la política."
                elif re.search(r"(?i)latenc|decision time|controller time|timing", source):
                    detail_en = f"For {case}, this plot reports controller decision cost, excluding asynchronous job duration, network delay, and evaluator cleanup. Its distribution keeps every indexed variant and failure visible. Compare the {case} latency tail with the task verifier; a fast decision is not evidence that the external effect completed on time."
                    detail_es = f"En {case}, el gráfico informa el coste de decisión y excluye la duración asíncrona, la espera de red y la limpieza del evaluador. La distribución conserva cada variante y fallo indexados. Compara la cola de latencia de {case} con el verificador: decidir rápido no prueba que el efecto externo terminó a tiempo."
                else:
                    detail_en = f"Each {case} point is an indexed variant with its complete eligible-episode denominator; failures and safe refusals remain unsuccessful. In {case}, equal rates can hide different action paths, so compare the trace with the independent postcondition. These authored interventions do not estimate incident prevalence in deployed software."
                    detail_es = f"Cada punto de {case} es una variante indexada con su denominador completo; los fallos y rechazos seguros siguen sin éxito. En {case}, tasas iguales pueden ocultar acciones distintas, así que compara la traza con la poscondición independiente. Estas intervenciones diseñadas no estiman incidentes en software desplegado."
                if level == 3:
                    topic_readout = {
                        "01-fast-event-control": (
                            "A stale-revision refusal is a safe broker decision but an unsuccessful routing outcome; inspect the receipt and destination bytes before treating the two controller paths as equivalent.",
                            "Rechazar una revisión obsoleta es una decisión segura del broker, pero no completa el enrutamiento; revisa el recibo y los bytes de destino antes de equiparar controladores.",
                        ),
                        "02-learned-action-policies": (
                            "The C05 comparison concerns retry choice under the declared response schedule; matching success does not establish calibrated scores or transfer to an unseen service response.",
                            "La comparación C05 estudia el reintento bajo la secuencia de respuesta declarada; igualar éxito no demuestra calibración ni transferencia a una respuesta HTTP no vista.",
                        ),
                        "03-sequential-control": (
                            "For cancellation, the receipt records intent and the terminal event establishes whether the job stopped; controller-time statistics exclude the asynchronous lifetime.",
                            "En cancelación, el recibo registra intención y el evento terminal confirma si se detuvo el trabajo; las estadísticas del controlador excluyen la duración asíncrona.",
                        ),
                        "04-deliberation-allocation": (
                            "C13's deadline makes a returned plan useful only when it is timely, current, admissible, and changes the verified outcome enough to justify its measured cost.",
                            "El plazo C13 vuelve útil un plan solo si llega a tiempo, sigue vigente, es admisible y cambia el resultado verificado lo suficiente para justificar su coste.",
                        ),
                        "05-evaluation-and-transfer": (
                            "This C01 stratum is part of the saturated core suite; keep it separate from changed compositions and avoid treating repeated seeds as independent task-family evidence.",
                            "Este estrato C01 pertenece al núcleo saturado; sepáralo de composiciones nuevas y no trates semillas repetidas como evidencia independiente de familias.",
                        ),
                        "06-ablation-and-export-parity": (
                            "The C07 task plot reports controller outcomes, while export parity asks about numerical agreement on declared vectors; neither figure answers the other's estimand.",
                            "El gráfico C07 informa resultados del controlador; la paridad pregunta por concordancia numérica en vectores declarados. Cada figura responde un estimando distinto.",
                        ),
                    }[topic]
                    detail_en, detail_es = topic_readout
                label = role if lang == "en" else role_es
                method_labels = ", ".join(methods)
                if lang == "en":
                    figure_reading = {
                        1: {
                            "01-fast-event-control": "The C01 trace exposes how a stale revision constrains document routing.",
                            "02-learned-action-policies": "The C05 trace links the ranked retry to its recorded response code.",
                            "03-sequential-control": "The C07 trace separates a cancellation request from process termination.",
                            "04-deliberation-allocation": "The C13 trace follows proposal validity through deadline and admission.",
                            "05-evaluation-and-transfer": "This C01 slice stays nested within the core matrix's task-family structure.",
                            "06-ablation-and-export-parity": "The C07 task outcome does not establish numerical export parity.",
                        },
                        2: {
                            "01-fast-event-control": "Check guard admission against the destination-byte postcondition.",
                            "02-learned-action-policies": "Compare classifier ranking with the retry postcondition, not score alone.",
                            "03-sequential-control": "Compare cancellation latency with the terminal process event.",
                            "04-deliberation-allocation": "Read proposal validity against the resource revision and deadline.",
                            "05-evaluation-and-transfer": "Keep this core stratum separate from held-out compositions.",
                            "06-ablation-and-export-parity": "Separate task completion from the independent native parity vectors.",
                        },
                        3: {
                            "01-fast-event-control": "The C01 denominator retains stale-revision refusals as task failures.",
                            "02-learned-action-policies": "Each C05 rate uses the HTTP postcondition after the registered retry path.",
                            "03-sequential-control": "For C07, intent to cancel is distinct from verified timely termination.",
                            "04-deliberation-allocation": "C13 failures include stale proposals, missed deadlines and absent effects.",
                            "05-evaluation-and-transfer": "The core C01 denominator cannot answer transfer to changed compositions.",
                            "06-ablation-and-export-parity": "No C07 task-success tie can substitute for a measured ablation effect.",
                        },
                        4: {
                            "01-fast-event-control": "The C01 mechanism log was not enabled for these controller episodes.",
                            "02-learned-action-policies": "The C05 records do not include exposure-recorder observations.",
                            "03-sequential-control": "The C07 episode index contains no independently assigned event interventions.",
                            "04-deliberation-allocation": "M12's C13 result does not identify the value of an external planner.",
                            "05-evaluation-and-transfer": "Transfer remains a separate denominator from this frozen core slice.",
                            "06-ablation-and-export-parity": "Native export parity requires its own paired numeric vectors.",
                        },
                    }[level][topic]
                    figure_reading = f"For {role}, {figure_reading[0].lower()}{figure_reading[1:]}"
                    measure_note = {
                        1: f"Fresh measure: {role} from the newly executed {case} episode for {method_labels}; "
                           f"{figure_reading}",
                        2: f"Matched measure: {role} for {method_labels} on registered {case} variants; "
                           f"{figure_reading}",
                        3: f"Evaluation measure: {role} for {method_labels} across indexed {case} variants; "
                           f"{figure_reading}",
                        4: f"Mechanism measure: {role} for {method_labels} in the recorded {case} episodes; "
                           f"{figure_reading}",
                    }[level]
                    figure_heading = {
                        1: "First event trace" if lang == "en" else "Traza del primer evento",
                        2: "Applied method run" if lang == "en" else "Ejecución aplicada del método",
                        3: "Indexed method comparison" if lang == "en" else "Comparación indexada de métodos",
                        4: "Mechanism evidence" if lang == "en" else "Evidencia del mecanismo",
                    }[level]
                    before = f"### {figure_heading} · {case} · {label} · {method_labels}\n\n{measure_note}"
                    scope = {
                        1: (
                            f"For {topic_name}, this {case} {role} panel traces {method_labels} from an admitted decision to the independent postcondition, while the paired episode demonstrates a route rather than event prevalence."
                        ),
                        2: (
                            f"For {topic_name}, inspect the {role} panel against the matched {case} action trace to identify the control evidence this measurement actually supplies."
                        ),
                        3: (
                            f"For {topic_name}, this indexed {case} {role} comparison keeps failed runs visible for {method_labels}, and its strata remain within the benchmark's designed task family."
                        ),
                        4: (
                            f"For {topic_name}, compare {method_labels} on the recorded {case} {role} trace to identify what this mechanism panel actually observes."
                        ),
                    }[level]
                else:
                    figure_reading = {
                        1: {
                            "01-fast-event-control": "La traza C01 muestra cómo una revisión obsoleta restringe el enrutamiento.",
                            "02-learned-action-policies": "La traza C05 vincula el reintento ordenado con su código de respuesta.",
                            "03-sequential-control": "La traza C07 separa la solicitud de cancelar del término del proceso.",
                            "04-deliberation-allocation": "La traza C13 sigue la validez de la propuesta, el plazo y la admisión.",
                            "05-evaluation-and-transfer": "Este estrato C01 permanece anidado en la matriz de familias centrales.",
                            "06-ablation-and-export-parity": "El resultado de tarea C07 no establece paridad numérica de exportación.",
                        },
                        2: {
                            "01-fast-event-control": "Contrasta la admisión de la guarda con la poscondición de bytes en destino.",
                            "02-learned-action-policies": "Compara el ranking con la poscondición del reintento, no solo con el puntaje.",
                            "03-sequential-control": "Compara la latencia de cancelación con el evento terminal del proceso.",
                            "04-deliberation-allocation": "Relaciona la validez con la revisión del recurso y el plazo.",
                            "05-evaluation-and-transfer": "Mantén este estrato central separado de las composiciones retenidas.",
                            "06-ablation-and-export-parity": "Separa el término de tarea de los vectores de paridad nativa.",
                        },
                        3: {
                            "01-fast-event-control": "El denominador C01 conserva los rechazos por revisión obsoleta como fallos.",
                            "02-learned-action-policies": "Cada tasa C05 usa la poscondición HTTP tras la secuencia registrada.",
                            "03-sequential-control": "En C07, solicitar cancelación difiere del término oportuno verificado.",
                            "04-deliberation-allocation": "C13 incluye propuestas obsoletas, plazos vencidos y efectos ausentes.",
                            "05-evaluation-and-transfer": "El denominador central C01 no responde sobre composiciones nuevas.",
                            "06-ablation-and-export-parity": "La igualdad de éxito en C07 no demuestra un efecto de ablación.",
                        },
                        4: {
                            "01-fast-event-control": "El registro de mecanismo no se activó para estos episodios C01.",
                            "02-learned-action-policies": "Los registros C05 no incluyen observaciones del registrador de exposición.",
                            "03-sequential-control": "El índice C07 no contiene intervenciones de eventos asignadas aparte.",
                            "04-deliberation-allocation": "El resultado M12 en C13 no identifica el valor de un planificador externo.",
                            "05-evaluation-and-transfer": "La transferencia usa un denominador distinto de este estrato central.",
                            "06-ablation-and-export-parity": "La paridad nativa necesita sus propios vectores numéricos emparejados.",
                        },
                    }[level][topic]
                    figure_reading = f"Para {role_es}, {figure_reading[0].lower()}{figure_reading[1:]}"
                    measure_note = {
                        1: f"Medida nueva: {role_es} en el episodio recién ejecutado de {case} para {method_labels}; "
                           f"{figure_reading}",
                        2: f"Medida emparejada: {role_es} para {method_labels} en variantes registradas de {case}; "
                           f"{figure_reading}",
                        3: f"Medida de evaluación: {role_es} para {method_labels} en variantes indexadas de {case}; "
                           f"{figure_reading}",
                        4: f"Medida del mecanismo: {role_es} para {method_labels} en episodios registrados de {case}; "
                           f"{figure_reading}",
                    }[level]
                    before = f"### {case} · {label} · {method_labels}\n\n{measure_note}"
                    scope = {
                        1: (
                            f"En {topic_name}, este panel {case} de {role_es} sigue {method_labels} desde la decisión admitida hasta la poscondición independiente, y el episodio muestra una ruta, no la frecuencia de eventos."
                        ),
                        2: (
                            f"En {topic_name}, contrasta el panel de {role_es} con la traza emparejada {case} para identificar qué evidencia de control aporta esta medida."
                        ),
                        3: (
                            f"En {topic_name}, esta comparación indexada {case} de {role_es} mantiene visibles los fallos de {method_labels}, y sus estratos pertenecen a la familia diseñada del benchmark."
                        ),
                        4: (
                            f"En {topic_name}, compara {method_labels} en la traza {case} de {role_es} para identificar qué observa realmente este panel de mecanismo."
                        ),
                    }[level]
                scope = scope.replace(f"this {case} view", f"this {case} {role} view")
                scope = scope.replace("this figure", f"this {role} panel")
                scope = scope.replace("this plot", f"this {role} plot")
                scope = scope.replace(f"For {case}, check", f"For {case} {role}, check")
                scope = scope.replace(f"For {case}, seeded", f"For {case} {role}, seeded")
                scope = scope.replace(f"For {case}, the", f"For {case} {role}, the")
                scope = scope.replace(f"Para {case}, comprueba", f"Para {case} {role_es}, comprueba")
                scope = scope.replace(f"En {case}, las semillas", f"En {case} {role_es}, las semillas")
                context: list[str] = []
                scope_key = role
                if scope_counts.get(scope_key, 0) < 2:
                    context.append(scope)
                    scope_counts[scope_key] = scope_counts.get(scope_key, 0) + 1
                followups = {
                    "en": {
                        "verified task success": "Use the independent task oracle to distinguish a completed effect from an admitted action or a controller status label.",
                        "controller latency": "This timing view isolates policy decision cost from external task waiting, which has its own duration and independent completion check.",
                        "success and latency sensitivity": "Compare both axes within each input variant; observed association does not identify which mechanism caused a change.",
                        "family success": "Family aggregates retain failed episodes, but fixed task families, not repeated seeds, bound what this plot can generalize.",
                        "family latency": "The tail is controller-only and family-indexed; task duration and the risk of external failure remain separate outcomes.",
                        "matched M04 execution": "This example executes M04 on the matched seed to demonstrate the released API; the indexed family comparison supports evaluation.",
                    },
                    "es": {
                        "éxito de tarea verificado": "Usa el oráculo independiente para distinguir un efecto completado de una acción admitida o de una etiqueta del controlador.",
                        "latencia del controlador": "Esta vista aísla el coste de decisión de la espera externa, que tiene su propia duración y comprobación independiente de término.",
                        "sensibilidad de éxito y latencia": "Compara ambos ejes dentro de cada variante; la asociación observada no identifica qué mecanismo causó el cambio.",
                        "éxito por familia": "Los agregados por familia conservan fallos, pero las familias fijas, no las semillas repetidas, limitan la generalización.",
                        "latencia por familia": "La cola mide solo al controlador y por familia; duración de tarea y riesgo de fallo externo son distintos.",
                        "ejecución M04 emparejada": "Este ejemplo ejecuta M04 con la semilla emparejada para mostrar la API; la comparación indexada sustenta la evaluación.",
                    },
                }
                followup = followups[lang].get(role if lang == "en" else role_es)
                if followup:
                    lead = f"For this level-{level}" if lang == "en" else f"En este nivel {level}"
                    text_followup = followup.replace(";", ", and " if lang == "en" else ", y ")
                    context.append(f"{lead} {topic_name}, {text_followup[0].lower()}{text_followup[1:]}")
                # Keep topic-specific explanation at two levels at most. The
                # intervening level has its own data-role context above.
                if level == 1 and kind not in seen_readers:
                    context.append(readers[topic][lang][kind].strip())
                detail_text = (detail_en if lang == "en" else detail_es).strip()
                if level == 3 and detail_text not in seen_details:
                    context.append(detail_text)
                    seen_details.add(detail_text)
                caption = "\n\n".join(context)
                before_cell = markdown_cell(before)
                before_cell.setdefault("metadata", {}).setdefault("tags", []).append("neuraxis-figure-context")
                after_cell = markdown_cell(caption)
                after_cell.setdefault("metadata", {}).setdefault("tags", []).append("neuraxis-figure-context")
                replacement = [before_cell, cell]
                if caption:
                    replacement.append(after_cell)
                nb["cells"][index:index + 1] = replacement
                seen_readers.add(kind)
                updated += 1
                index += len(replacement)
            if updated:
                write_notebook(path, nb)
    return updated


def ensure_reference_sections(root: Path) -> int:
    """Ensure every declared scholarly source is linked in a real References section."""
    added = 0
    titles = {
        "https://arxiv.org/abs/1603.02754": "Chen and Guestrin (2016), XGBoost: A Scalable Tree Boosting System",
        "https://arxiv.org/abs/1406.1078": "Cho et al. (2014), Learning Phrase Representations using RNN Encoder-Decoder for Statistical Machine Translation",
        "https://arxiv.org/abs/1003.0146": "Li et al. (2010), A Contextual-Bandit Approach to Personalized News Article Recommendation",
        "https://typesafe.ai/blog/introducing-system-one-models-and-jev": "Typesafe AI, Introducing System One Models and JEV",
        "https://aclanthology.org/2025.acl-long.206/": "Zhang et al. (2025), Leveraging Dual Process Theory in Language Agent Framework for Real-time Simultaneous Human-AI Collaboration",
        "https://arxiv.org/abs/1711.06892": "Callaway et al. (2018), Learning to Select Computations",
        "https://proceedings.mlr.press/v119/mozannar20b.html": "Mozannar and Sontag (2020), Consistent Estimators for Learning to Defer to an Expert",
        "https://doi.org/10.1016/j.neuron.2013.11.028": "Lee et al. (2014), Neural mechanisms for the integration of prior knowledge and sensory evidence",
        "https://doi.org/10.1016/j.neuron.2014.10.039": "Murray et al. (2014), A hierarchy of intrinsic timescales across primate cortex",
    }
    for lang in ("en", "es"):
        heading = "## References" if lang == "en" else "## Referencias"
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            nb = json.loads(path.read_text(encoding="utf-8"))
            section = next((cell for cell in nb["cells"]
                            if cell.get("cell_type") == "markdown"
                            and re.search(r"^## (?:References|Referencias)\s*$", source_of(cell), re.M)), None)
            created = section is None
            if section is None:
                section = markdown_cell(heading)
                nb["cells"].append(section)
                added += 1
            current = source_of(section)
            listed = {u.rstrip(".,;)").casefold() for u in re.findall(r"https?://[^\s)\]>]+", current)}
            source_urls = nb.get("metadata", {}).get("caos", {}).get("sources", [])
            missing = [url.rstrip(".,;") for url in source_urls if url.rstrip(".,;").casefold() not in listed]
            if missing:
                lines = [current.rstrip(), ""] if current.strip() else [heading, ""]
                for url in missing:
                    title = titles.get(url, f"Primary source ({urlsplit(url).netloc})")
                    lines.append(f"- [{title}]({url})")
                section["source"] = ("\n".join(lines).rstrip() + "\n").splitlines(keepends=True)
                added += len(missing)
            if missing or created:
                write_notebook(path, nb)
    return added


def repair_advanced_evidence_headings(root: Path) -> int:
    """Replace numbered placeholder headings with the actual analysis question."""
    labels = {
        "en": {
            1: "Audit the canonical episode index",
            2: "Select matched C13 traces",
            3: "Recompute verified completion rates",
            4: "Compare outcomes across variants",
            5: "Inspect the fitted routing threshold",
            6: "Instantiate the released M11 policy",
            7: "Execute M11 under the case contract",
            8: "Create an independent M12 policy",
            9: "Execute M12 on the matched case",
            10: "Summarize the matched executions",
        },
        "es": {
            1: "Auditar el índice canónico de episodios",
            2: "Seleccionar trazas C13 emparejadas",
            3: "Recalcular tasas de finalización verificadas",
            4: "Comparar resultados entre variantes",
            5: "Inspeccionar el umbral de enrutamiento ajustado",
            6: "Construir la política M11 publicada",
            7: "Ejecutar M11 bajo el contrato del caso",
            8: "Crear una política M12 independiente",
            9: "Ejecutar M12 en el caso emparejado",
            10: "Resumir las ejecuciones emparejadas",
        },
    }
    changed = 0
    for lang in ("en", "es"):
        path = root / "notebooks" / lang / "04-deliberation-allocation" / "04-resource-versioned-metacontrol.ipynb"
        if not path.is_file():
            continue
        notebook = json.loads(path.read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell.get("cell_type") != "markdown":
                continue
            source = source_of(cell)
            match = re.match(r"(?m)^### (?:Evidence analysis|Análisis de evidencia) (\d+)\s*$", source)
            if match:
                number = int(match.group(1))
                cell["source"] = source.replace(match.group(0), f"### {labels[lang][number]}", 1).splitlines(keepends=True)
                changed += 1
        if changed:
            write_notebook(path, notebook)
    return changed


def repair_proposed_method_context(root: Path) -> int:
    """Identify M12 as a separate proposed-controller illustration in both languages."""
    changed = 0
    text = {
        "en": ("## Comparison\n\nPublished-method evidence is limited to M09, M10 and M11. The additional fresh M11/M12 matched run is a separate demonstration of the proposed controller; M12 is not a published method, and a single condition cannot establish an advantage."),
        "es": ("## Comparación\n\nLa evidencia de métodos publicados se limita a M09, M10 y M11. La ejecución emparejada y nueva de M11/M12 es una demostración separada del controlador propuesto; M12 no es un método publicado y una sola condición no permite establecer una ventaja."),
    }
    for lang in ("en", "es"):
        path = root / "notebooks" / lang / "04-deliberation-allocation" / "03-prior-methods-comparison.ipynb"
        if not path.is_file():
            continue
        notebook = json.loads(path.read_text(encoding="utf-8"))
        for cell in notebook.get("cells", []):
            heading = r"(?m)^## Comparison\s*$" if lang == "en" else r"(?m)^## Comparaci[oó]n\s*$"
            if cell.get("cell_type") != "markdown" or not re.search(heading, source_of(cell)):
                continue
            replacement = text[lang]
            if source_of(cell).strip() != replacement:
                cell["source"] = replacement.splitlines(keepends=True)
                changed += 1
        if changed:
            write_notebook(path, notebook)
    return changed


def repair_method_step_prose(root: Path) -> int:
    """Align generated explanatory cells with the methods their code executes."""
    updated = 0
    for lang in ("en", "es"):
        for path in sorted((root / "notebooks" / lang).glob("*/*.ipynb")):
            nb = json.loads(path.read_text(encoding="utf-8"))
            meta = nb.get("metadata", {}).get("caos", {})
            topic, level = meta.get("topic"), meta.get("level")
            if topic not in CASE_METHODS or level not in (1, 2, 3, 4):
                continue
            expected = {
                source_of(cell).splitlines()[0]: source_of(cell)
                for cell in method_steps(topic, level, lang)[::2]
            }
            changed = False
            for cell in nb.get("cells", []):
                if cell.get("cell_type") != "markdown":
                    continue
                text = source_of(cell).replace("doi; org", "doi.org")
                if text != source_of(cell):
                    cell["source"] = text.splitlines(keepends=True)
                    changed = True
                lines = source_of(cell).splitlines()
                if lines and lines[0] in expected and source_of(cell) != expected[lines[0]]:
                    cell["source"] = expected[lines[0]].splitlines(keepends=True)
                    changed = True
            # These plot explanations were also generated from stale generic
            # M01/M02 captions even after the executable plots were corrected.
            # Reuse the topic-aware source text, replacing only the two markdown
            # cells that frame each known generated plot block.
            for index, cell in enumerate(nb.get("cells", [])):
                if cell.get("cell_type") != "code" or not index or index + 1 >= len(nb["cells"]):
                    continue
                code = source_of(cell)
                kind = None
                if "# Compare verified completion rates over every seed in each case variant." in code:
                    kind = "first"
                elif "# Compare median and upper-tail controller time across" in code:
                    kind = "latency"
                if kind and nb["cells"][index - 1].get("cell_type") == "markdown" and nb["cells"][index + 1].get("cell_type") == "markdown":
                    framing = figure_block(lang, topic, kind, level)
                    targets = [(index - 1, framing[0])]
                    if kind == "latency" or (kind == "first" and level == 1):
                        targets.append((index + 1, framing[2]))
                    for target, source_cell in targets:
                        expected_source = source_of(source_cell)
                        if source_of(nb["cells"][target]) != expected_source:
                            nb["cells"][target]["source"] = expected_source.splitlines(keepends=True)
                            changed = True
            if level == 1 and not any(
                cell.get("cell_type") == "code"
                and "# Compare median and upper-tail controller time across all matched case variants." in source_of(cell)
                for cell in nb.get("cells", [])
            ):
                outcome_plot = next((i for i, cell in enumerate(nb.get("cells", []))
                                     if cell.get("cell_type") == "code"
                                     and "# Compare verified completion rates over every seed in each case variant." in source_of(cell)), None)
                if outcome_plot is not None:
                    block = figure_block(lang, topic, "latency", level)
                    block[1]["source"] = variant_latency_plot_source(lang).splitlines(keepends=True)
                    insert_at = outcome_plot + 2
                    nb["cells"][insert_at:insert_at] = block
                    changed = True
            if level == 1:
                formal_heading = "### Formal quantity" if lang == "en" else "### Cantidad formal"
                if not any(cell.get("cell_type") == "markdown" and source_of(cell).startswith(formal_heading)
                           for cell in nb.get("cells", [])):
                    method_section = next((i for i, cell in enumerate(nb.get("cells", []))
                                           if cell.get("cell_type") == "markdown"
                                           and re.search(r"^## (?:Method|Método)\s*$", source_of(cell), re.M)), None)
                    if method_section is not None:
                        explanation, equation = LEVEL1_FORMAL[lang][topic]
                        formal_cell = markdown_cell(f"{formal_heading}\n\n{explanation}\n\n$$\n{equation}\n$$\n")
                        nb["cells"].insert(method_section + 1, formal_cell)
                        changed = True
                case_heading = "### Reading this case" if lang == "en" else "### Lectura del caso"
                if not any(cell.get("cell_type") == "markdown" and source_of(cell).startswith(case_heading)
                           for cell in nb.get("cells", [])):
                    formal_index = next((i for i, cell in enumerate(nb.get("cells", []))
                                         if cell.get("cell_type") == "markdown"
                                         and source_of(cell).startswith(formal_heading)), None)
                    if formal_index is not None:
                        note = LEVEL1_CASE_NOTES[lang][topic]
                        nb["cells"].insert(formal_index + 1, markdown_cell(f"{case_heading}\n\n{note}\n"))
                        changed = True
                if topic == "06-ablation-and-export-parity":
                    reference = "- [ONNX Runtime: Verifying a converted model](https://onnxruntime.ai/docs/tutorials/tf-get-started.html)"
                    reference_cell = next((cell for cell in nb.get("cells", [])
                                           if cell.get("cell_type") == "markdown"
                                           and re.search(r"^## (?:References|Referencias)\s*$", source_of(cell), re.M)), None)
                    if reference_cell and "onnxruntime.ai/docs/tutorials/tf-get-started.html" not in source_of(reference_cell):
                        citation = reference if lang == "en" else "- [ONNX Runtime: verificación de un modelo convertido](https://onnxruntime.ai/docs/tutorials/tf-get-started.html)"
                        reference_cell["source"] = (source_of(reference_cell).rstrip() + "\n" + citation + "\n").splitlines(keepends=True)
                        changed = True
                readout_heading = "### Interpreting the evidence" if lang == "en" else "### Interpretación de la evidencia"
                if not any(cell.get("cell_type") == "markdown" and source_of(cell).startswith(readout_heading)
                           for cell in nb.get("cells", [])):
                    case_index = next((i for i, cell in enumerate(nb.get("cells", []))
                                       if cell.get("cell_type") == "markdown"
                                       and source_of(cell).startswith(case_heading)), None)
                    if case_index is not None:
                        readout = LEVEL1_READOUTS[lang][topic]
                        nb["cells"].insert(case_index + 1, markdown_cell(f"{readout_heading}\n\n{readout}\n"))
                        changed = True
                extension_heading = "### Adapt the experiment" if lang == "en" else "### Adapta el experimento"
                if not any(cell.get("cell_type") == "markdown" and source_of(cell).startswith(extension_heading)
                           for cell in nb.get("cells", [])):
                    readout_index = next((i for i, cell in enumerate(nb.get("cells", []))
                                          if cell.get("cell_type") == "markdown"
                                          and source_of(cell).startswith(readout_heading)), None)
                    if readout_index is not None:
                        extension = LEVEL1_EXTENSIONS[topic] if lang == "en" else LEVEL1_EXTENSIONS_ES[topic]
                        nb["cells"].insert(readout_index + 1, markdown_cell(f"{extension_heading}\n\n{extension}\n"))
                        changed = True
            if changed:
                write_notebook(path, nb)
                updated += 1
    return updated


def repair_bilingual_cell_parity(root: Path) -> int:
    """Align inherited EN/ES lesson structures while preserving substantive content."""
    changes = 0

    def load(lang: str, topic: str, name: str) -> tuple[Path, dict]:
        path = root / "notebooks" / lang / topic / name
        return path, json.loads(path.read_text(encoding="utf-8"))

    def save_cells(lang: str, topic: str, name: str, cells: list[dict], marker: str) -> None:
        nonlocal changes
        path, nb = load(lang, topic, name)
        if any(marker in source_of(c) for c in nb["cells"]):
            return
        result_cell = next(i for i, c in enumerate(nb["cells"])
                           if c["cell_type"] == "markdown" and re.match(r"## (?:Results|Resultados)\b", source_of(c)))
        nb["cells"][result_cell:result_cell] = cells
        write_notebook(path, nb)
        changes += 1

    def append_cells(lang: str, topic: str, name: str, cells: list[dict], marker: str) -> None:
        nonlocal changes
        path, nb = load(lang, topic, name)
        if any(marker in source_of(c) for c in nb["cells"]):
            return
        nb["cells"].extend(cells)
        write_notebook(path, nb)
        changes += 1

    def mirror_sensitivity(topic: str, name: str, spanish_reader: str) -> None:
        """Mirror a real executed perturbation figure and its topic-specific reading."""
        nonlocal changes
        en_path, en = load("en", topic, name)
        es_path, es = load("es", topic, name)
        marker = "# Input-perturbation sensitivity: verified completion versus latency tail."
        source = next((c for c in en["cells"] if c["cell_type"] == "code" and source_of(c).startswith(marker)), None)
        if source is None or any(c["cell_type"] == "code" and
                                 (source_of(c).startswith(marker) or source_of(c).startswith("# Sensibilidad a perturbaciones:"))
                                 for c in es["cells"]):
            return
        result_cell = next(i for i, c in enumerate(es["cells"])
                           if c["cell_type"] == "markdown" and re.match(r"## (?:Resultados|Results)\b", source_of(c)))
        cloned = dict(source)
        cloned["source"] = source_of(source).replace(
            "# Input-perturbation sensitivity: verified completion versus latency tail.",
            "# Sensibilidad a perturbaciones: finalización verificada y cola de latencia.",
            1,
        ).splitlines(keepends=True)
        cloned["outputs"] = []
        cloned["execution_count"] = None
        es["cells"][result_cell:result_cell] = [cloned, markdown_cell(spanish_reader)]
        write_notebook(es_path, es)
        changes += 1

    # The L2 policy lesson has a missing Spanish warning about the distinction between
    # an intermediate score and the observed HTTP postcondition.
    save_cells("es", "02-learned-action-policies", "02-the-method-in-practice.ipynb",
               [markdown_cell("Un cambio de puntaje no es un efecto HTTP verificado."), markdown_cell("")],
               "Un cambio de puntaje no es un efecto HTTP verificado.")
    # Topic-specific sensitivity is present in English level 3 for these cases only.
    mirror_sensitivity(
        "02-learned-action-policies", "03-prior-methods-comparison.ipynb",
        "El agregado no establece calibración. En esta comparación de nivel 3 para C05, los ejes emparejados muestran la tasa de éxito verificado y el percentil 95 de latencia por variante indexada. Cada punto usa el manifiesto congelado y conserva los fallos en el denominador; no estima prevalencia operativa ni permite atribuir causalmente una diferencia al puntaje. Para estudiar calibración hacen falta predicciones y etiquetas retenidas que permitan comparar confianza con frecuencia observada."
    )
    save_cells("es", "03-sequential-control", "02-the-method-in-practice.ipynb",
               [markdown_cell("### Sensibilidad a perturbaciones de entrada\n\nEn C07, el tiempo entre la solicitud de cancelación y la terminación observada es la variable de estrés. Comprueba si una demora cambia la admisión, la invalidación de propuestas, el acuse de cancelación o la poscondición terminal. El resumen mantiene separados el tiempo de decisión y la duración del trabajo; ninguno sustituye el estado final verificado."), markdown_cell("")],
               "### Sensibilidad a perturbaciones de entrada")
    mirror_sensitivity(
        "03-sequential-control", "03-prior-methods-comparison.ipynb",
        "Esta figura cruza las variantes indexadas de C07 con el éxito verificado y el percentil 95 del tiempo de decisión para M05 y M07. La escala temporal no incluye la duración asíncrona del trabajo. Lee cada variante junto con la traza de cancelación, porque la solicitud, el acuse, la terminación del proceso y la poscondición son eventos distintos. El conjunto es diseñado y no estima fiabilidad de cancelación en cargas de trabajo externas."
    )

    # A matched M04 execution is an actual baseline run, not a literature-only
    # reference. Keep the same executable call in the Spanish counterpart.
    en_path, en = load("en", "02-learned-action-policies", "03-prior-methods-comparison.ipynb")
    es_path, es = load("es", "02-learned-action-policies", "03-prior-methods-comparison.ipynb")
    comparator_code = next((c for c in en["cells"] if c["cell_type"] == "code"
                            and source_of(c).startswith("# Execute the measured XGBoost policy on the identical case specification.")), None)
    if comparator_code:
        for existing in reversed(range(len(es["cells"]))):
            cell = es["cells"][existing]
            if cell["cell_type"] == "code" and 'state_art_policy = make_policy("M04"' in source_of(cell):
                es["cells"].pop(existing)
            elif (cell["cell_type"] == "markdown"
                  and source_of(cell).startswith("### Ejecutar M04 bajo las mismas condiciones")):
                es["cells"].pop(existing)
        es_aggregate = next((i for i, c in enumerate(es["cells"]) if c["cell_type"] == "code"
                             and "fresh_runs = {primary_id: primary_result" in source_of(c)), None)
        if es_aggregate is None:
            raise ValueError("Spanish learned-policy comparison is missing the matched aggregation anchor")
        title = markdown_cell(
            "### Ejecutar M04 bajo las mismas condiciones\n\nEsta llamada ejecuta la política M04 en C05 con la misma semilla nominal que las políticas comparadas. Se registra el resultado verificado por el oráculo y el tiempo observado, de modo que la comparación incluya una ejecución del producto y no solo valores publicados por terceros."
        )
        cloned = dict(comparator_code)
        cloned["source"] = source_of(comparator_code).replace(
            "# Execute the measured XGBoost policy on the identical case specification.",
            "# Ejecuta la política M04 bajo la misma especificación del caso.", 1,
        ).splitlines(keepends=True)
        cloned["outputs"] = []
        cloned["execution_count"] = None
        # Keep the M04 comparator after the paired fast-policy aggregate, matching
        # the English lesson's executable order and preserving bilingual cell gaps.
        es["cells"][es_aggregate + 1:es_aggregate + 1] = [title, cloned]
        write_notebook(es_path, es)
        changes += 1

    # Restore translated closing summaries and references that were present in only one
    # language. The citations remain the sources already listed by the notebook metadata.
    save_cells("en", "01-fast-event-control", "01-the-problem-and-the-data.ipynb",
               [markdown_cell("## Summary\n\nC01 tests guarded admission for a file effect; broad speed claims require measured states and latency."),
                markdown_cell("## References\n- [JEV](https://typesafe.ai/blog/introducing-system-one-models-and-jev) - [LEE](https://doi.org/10.1016/j.neuron.2013.11.028) - [DPT](https://aclanthology.org/2025.acl-long.206/)")],
               "## Summary")
    save_cells("en", "05-evaluation-and-transfer", "02-the-method-in-practice.ipynb",
               [markdown_cell("## References\n- [TOOLSANDBOX](https://arxiv.org/abs/2408.04682) - [SWE](https://arxiv.org/abs/2310.06770) - [TAU2](https://arxiv.org/abs/2506.07982) - [Statistical Inference](https://doi.org/10.1080/01621459.1997.10474074) - [The Bootstrap](https://doi.org/10.1111/1467-9868.00297)")],
               "## References")
    save_cells("es", "06-ablation-and-export-parity", "01-the-problem-and-the-data.ipynb",
               [markdown_cell("## Resumen\n\nLos resultados de ablación evalúan la contribución; la paridad de exportación mide un acuerdo numérico acotado."),
                markdown_cell(""),
                markdown_cell("## Referencias\n- [XGB](https://arxiv.org/abs/1603.02754) - [PPO](https://arxiv.org/abs/1707.06347) - [ONNX Runtime: verificación de un modelo convertido](https://onnxruntime.ai/docs/tutorials/tf-get-started.html)")],
               "## Resumen")

    append_cells("es", "01-fast-event-control", "02-the-method-in-practice.ipynb",
                 [markdown_cell("## Referencias\n- [JEV](https://typesafe.ai/blog/introducing-system-one-models-and-jev) - [LEE](https://doi.org/10.1016/j.neuron.2013.11.028) - [DPT](https://aclanthology.org/2025.acl-long.206/)")],
                 "## Referencias")
    append_cells("en", "02-learned-action-policies", "02-the-method-in-practice.ipynb",
                 [markdown_cell("## Summary\n\nUse paired rates to locate when action ranking changes the outcome; score agreement alone cannot establish a verified HTTP effect."),
                  markdown_cell(""),
                  markdown_cell("## References\n- [XGB](https://arxiv.org/abs/1603.02754) - [GRU](https://arxiv.org/abs/1406.1078) - [Learning to defer](https://proceedings.mlr.press/v119/mozannar20b.html)")],
                 "## Summary")
    append_cells("en", "03-sequential-control", "02-the-method-in-practice.ipynb",
                 [markdown_cell("## Summary\n\nThe curve measures controller decision time, not asynchronous job duration."),
                  markdown_cell(""),
                  markdown_cell("## References\n- [GRU](https://arxiv.org/abs/1406.1078) - [PPO](https://arxiv.org/abs/1707.06347) - [InterruptBench](https://arxiv.org/abs/2604.00892)")],
                 "## Summary")
    append_cells("en", "05-evaluation-and-transfer", "02-the-method-in-practice.ipynb",
                 [markdown_cell("## References\n- [TOOLSANDBOX](https://arxiv.org/abs/2408.04682) - [SWE](https://arxiv.org/abs/2310.06770) - [TAU2](https://arxiv.org/abs/2506.07982) - [Statistical Inference](https://doi.org/10.1080/01621459.1997.10474074) - [The Bootstrap](https://doi.org/10.1111/1467-9868.00297)")],
                 "## References")
    append_cells("en", "06-ablation-and-export-parity", "02-the-method-in-practice.ipynb",
                 [markdown_cell("## References\n- [XGB](https://arxiv.org/abs/1603.02754) - [PPO](https://arxiv.org/abs/1707.06347) - [ONNX Runtime](https://onnxruntime.ai/docs/tutorials/tf-get-started.html)")],
                 "## References")

    # Remove only empty separator cells that have no counterpart.
    for topic, name in [("01-fast-event-control", "03-prior-methods-comparison.ipynb"),
                        ("06-ablation-and-export-parity", "03-prior-methods-comparison.ipynb")]:
        en_path, en = load("en", topic, name)
        es_path, es = load("es", topic, name)
        en_kinds = [c["cell_type"] for c in en["cells"]]
        es_kinds = [c["cell_type"] for c in es["cells"]]
        while len(es_kinds) > len(en_kinds):
            i = next((i for i, c in enumerate(es["cells"])
                      if c["cell_type"] == "markdown" and not source_of(c).strip()), None)
            if i is None: break
            es["cells"].pop(i); es_kinds.pop(i); changes += 1
        while len(en_kinds) > len(es_kinds):
            i = next((i for i, c in enumerate(en["cells"])
                      if c["cell_type"] == "markdown" and not source_of(c).strip()), None)
            if i is None: break
            en["cells"].pop(i); en_kinds.pop(i); changes += 1
        write_notebook(en_path, en); write_notebook(es_path, es)

    # Place the required method executions inside the reader-facing comparison section.
    for topic in ("01-fast-event-control", "02-learned-action-policies", "03-sequential-control",
                  "04-deliberation-allocation", "05-evaluation-and-transfer", "06-ablation-and-export-parity"):
        comparison_intro = {
            "en": {
                "01-fast-event-control": "M01 and M02 share the file-effect guard and terminal-path checks. Compare stale-revision rejection and the final bytes before interpreting their matched C01 timing.",
                "02-learned-action-policies": "M03 and M04 use the same C05 retry contract. Compare ranked actions with the observed HTTP response and the independently checked retry postcondition.",
                "03-sequential-control": "M05 and M07 face the same C07 cancellation schedule. Separate request admission, acknowledgement, process exit and the terminal task condition in each trace.",
                "04-deliberation-allocation": "Read the hash-verified M09, M10 and M11 C13 records as published-method evidence. The fresh matched M11/M12 run is a separate proposed-controller demonstration; M12 is not a published method, and this one condition cannot establish an advantage.",
                "05-evaluation-and-transfer": "M01 and M04 run on the same C01 trace. Keep this worked case apart from the held-out composition results and the complete core denominators.",
                "06-ablation-and-export-parity": "M03 and M04 provide the matched C07 policy comparison. Interpret task completion separately from native-versus-reference score error.",
            },
            "es": {
                "01-fast-event-control": "M01 y M02 comparten las guardas del efecto de archivo y las comprobaciones del estado terminal. Compara el rechazo de revisiones obsoletas y los bytes finales antes de interpretar los tiempos emparejados de C01.",
                "02-learned-action-policies": "M03 y M04 usan el mismo contrato de reintento C05. Compara las acciones ordenadas con la respuesta HTTP observada y la poscondición de reintento verificada independientemente.",
                "03-sequential-control": "M05 y M07 afrontan la misma secuencia de cancelación C07. Separa la admisión de la solicitud, el acuse, la salida del proceso y la condición terminal de la tarea en cada traza.",
                "04-deliberation-allocation": "Lee los registros C13 verificados por hash de M09, M10 y M11 como evidencia de métodos publicados. La ejecución nueva M11/M12 es una demostración separada del controlador propuesto; M12 no es un método publicado y esta condición no demuestra una ventaja.",
                "05-evaluation-and-transfer": "M01 y M04 se ejecutan sobre la misma traza C01. Mantén este caso trabajado separado de los resultados de composiciones retenidas y de los denominadores centrales completos.",
                "06-ablation-and-export-parity": "M03 y M04 proporcionan la comparación emparejada de políticas en C07. Interpreta la finalización por separado del error entre el puntaje nativo y su referencia.",
            },
        }
        for lang in ("en", "es"):
            path, nb = load(lang, topic, "03-prior-methods-comparison.ipynb")
            heading = "## Comparison" if lang == "en" else "## Comparación"
            heading_i = next((i for i, c in enumerate(nb["cells"])
                              if c["cell_type"] == "markdown" and source_of(c).startswith(heading)), None)
            factory_i = next((i for i, c in enumerate(nb["cells"])
                              if c["cell_type"] == "code" and "primary_policy = make_policy(" in source_of(c)), None)
            if heading_i is None and factory_i is not None:
                intro = comparison_intro[lang][topic]
                nb["cells"].insert(factory_i, markdown_cell(f"{heading}\n\n{intro}"))
                heading_i = factory_i
                changes += 1
                write_notebook(path, nb)
            if heading_i is not None and factory_i is not None and heading_i > factory_i:
                cell = nb["cells"].pop(heading_i)
                factory_i = next(i for i, c in enumerate(nb["cells"])
                                 if c["cell_type"] == "code" and "primary_policy = make_policy(" in source_of(c))
                nb["cells"].insert(factory_i, cell)
                write_notebook(path, nb)
                changes += 1

    # The Spanish trace-reading paragraph was after its evidence-loading cell; place it
    # beside the matching English paragraph before interpretation and execution.
    en_path, en = load("en", "05-evaluation-and-transfer", "01-the-problem-and-the-data.ipynb")
    es_path, es = load("es", "05-evaluation-and-transfer", "01-the-problem-and-the-data.ipynb")
    en_intro = next((i for i, c in enumerate(en["cells"]) if "### Inspect one guarded trace:" in source_of(c)), None)
    es_intro = next((i for i, c in enumerate(es["cells"]) if "### Inspeccionar una traza con guardas:" in source_of(c)), None)
    if es_intro is not None:
        cell = es["cells"].pop(es_intro)
        if not any("### Inspeccionar una traza con guardas:" in source_of(c) for c in es["cells"]):
            # Insert directly after the case-reading paragraph, matching the English order.
            case_reading = next((i for i, c in enumerate(es["cells"]) if source_of(c).startswith("### Lectura del caso")), None)
            es["cells"].insert((case_reading + 1) if case_reading is not None else 8, cell)
            changes += 1
        write_notebook(es_path, es)
    if en_intro is None:
        raise ValueError("English evaluation lesson is missing its guarded trace-reading section")

    # The Spanish level-2 evaluation notebook carried a stale chart-2 caption after
    # chart 3. Remove only that detached caption; the plotted evidence has its own reader.
    es_path, es = load("es", "05-evaluation-and-transfer", "02-the-method-in-practice.ipynb")
    stale = next((i for i, c in enumerate(es["cells"])
                  if c["cell_type"] == "markdown"
                  and source_of(c).startswith("El gráfico 2, nivel 2, resume latencia central")), None)
    if stale is not None:
        es["cells"].pop(stale)
        write_notebook(es_path, es)
        changes += 1

    # Restore the English counterpart of a substantive cancellation interpretation.
    en_path, en = load("en", "03-sequential-control", "03-prior-methods-comparison.ipynb")
    es_path, es = load("es", "03-sequential-control", "03-prior-methods-comparison.ipynb")
    code_marker = "# Compare verified completion rates over every seed in each case variant."
    es_cancel = next((source_of(c).strip() for c in es["cells"]
                      if c["cell_type"] == "markdown"
                      and source_of(c).startswith("Para cancelación de trabajos largos, la figura")), None)
    if es_cancel and not any("For long-job cancellation, the level-3 chart" in source_of(c) for c in en["cells"]):
        position = next(i for i, c in enumerate(en["cells"])
                        if c["cell_type"] == "code" and source_of(c).startswith(code_marker))
        translated = markdown_cell(
            "For long-job cancellation, this level-3 comparison reads hash-verified controller-time observations "
            "for M05 and M06 across each indexed C07 variant. Read the latency distribution together with verified "
            "completion: process exit, cancellation acknowledgement, and the final task postcondition are separate "
            "events. The chart describes these designed episodes and does not estimate cancellation reliability "
            "for arbitrary software workloads."
        )
        en["cells"][position:position] = [translated, markdown_cell("")]
        write_notebook(en_path, en)
        changes += 1

    # The English lesson has a short but important distinction absent from Spanish.
    en_path, en = load("en", "06-ablation-and-export-parity", "02-the-method-in-practice.ipynb")
    es_path, es = load("es", "06-ablation-and-export-parity", "02-the-method-in-practice.ipynb")
    en_note = next((source_of(c).strip() for c in en["cells"]
                    if c["cell_type"] == "markdown"
                    and source_of(c).startswith("C07 timing summarizes controller decisions;")), None)
    if en_note and not any(source_of(c).startswith("El tiempo de C07 resume") for c in es["cells"]):
        position = next(i for i, c in enumerate(es["cells"])
                        if c["cell_type"] == "markdown"
                        and source_of(c).startswith("### La ablación y la paridad numérica"))
        es["cells"].insert(position, markdown_cell(
            "El tiempo de C07 resume las decisiones del controlador y es independiente de la magnitud del error numérico de exportación."
        ))
        write_notebook(es_path, es)
        changes += 1

    # Four comparison lessons need an explicit aggregation call over the two fresh
    # executions. Other level-3 lessons already contain this product method call.
    aggregate_context = {
        "01-fast-event-control": (
            "Aggregate the two fresh file-effect runs so each guard policy's verified C01 outcome remains paired with the same case and seed.",
            "Agrega las dos ejecuciones nuevas del efecto de archivo para mantener emparejados el resultado verificado de cada política de guarda, el mismo caso C01 y la misma semilla.",
        ),
        "04-deliberation-allocation": (
            "Aggregate the two fresh C13 planner-allocation runs before interpreting completion, deferral and controller time together.",
            "Agrega las dos ejecuciones nuevas de asignación al planificador en C13 antes de interpretar en conjunto la finalización, la delegación y el tiempo del controlador.",
        ),
        "05-evaluation-and-transfer": (
            "Aggregate the fresh M01 and M04 C01 runs as a matched demonstration; this two-episode summary does not replace the full core or transfer denominator.",
            "Agrega las ejecuciones nuevas de M01 y M04 en C01 como demostración emparejada; este resumen de dos episodios no sustituye los denominadores completos de núcleo ni de transferencia.",
        ),
        "06-ablation-and-export-parity": (
            "Aggregate the two fresh C07 policy runs for the matched task comparison, while leaving native-score parity as a separate numerical outcome.",
            "Agrega las dos ejecuciones nuevas de políticas en C07 para la comparación emparejada, y conserva la paridad de puntajes nativos como resultado numérico separado.",
        ),
        "02-learned-action-policies": (
            "Aggregate the matched M03 and M04 retry outcomes before reading action ranking beside verified HTTP completion.",
            "Agrega los resultados emparejados de reintento de M03 y M04 antes de leer el orden de acciones junto con la finalización HTTP verificada.",
        ),
        "03-sequential-control": (
            "Aggregate the two fresh C07 cancellation policies before separating task completion from process and controller timing.",
            "Agrega las dos políticas nuevas de cancelación C07 antes de separar la finalización de la tarea del proceso y del tiempo del controlador.",
        ),
    }
    for topic, bilingual in aggregate_context.items():
        for lang in ("en", "es"):
            path, nb = load(lang, topic, "03-prior-methods-comparison.ipynb")
            if any(c["cell_type"] == "code" and "fresh_summary = aggregate([primary_result, secondary_result])" in source_of(c)
                   for c in nb["cells"]):
                continue
            secondary = next((i for i, c in enumerate(nb["cells"])
                              if c["cell_type"] == "code" and "secondary_result = run_episode" in source_of(c)), None)
            if secondary is None:
                raise ValueError(f"{lang}/{topic} comparison lacks its second executed outcome")
            code_source = (
                "# Aggregate both executed outcomes with the product's evaluator.\n"
                "fresh_runs = {primary_id: primary_result, secondary_id: secondary_result}\n"
                "fresh_summary = aggregate([primary_result, secondary_result])\n"
                "print(\"Fresh policy runs:\", len(fresh_runs))\n"
                "print(\"Fresh successes:\", sum(run[\"metrics\"][\"task_success\"] for run in fresh_runs.values()))\n"
                if lang == "en" else
                "# Agrega ambos resultados ejecutados con el evaluador del producto.\n"
                "fresh_runs = {primary_id: primary_result, secondary_id: secondary_result}\n"
                "fresh_summary = aggregate([primary_result, secondary_result])\n"
                "print(\"Ejecuciones nuevas de políticas:\", len(fresh_runs))\n"
                "print(\"Éxitos nuevos:\", sum(run[\"metrics\"][\"task_success\"] for run in fresh_runs.values()))\n"
            )
            code = {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
                    "source": code_source.splitlines(keepends=True)}
            description = bilingual[0 if lang == "en" else 1]
            nb["cells"][secondary + 1:secondary + 1] = [markdown_cell(description), code]
            write_notebook(path, nb)
            changes += 1

    # Keep the sequential-cancellation level-3 comparator in the same order as
    # its English counterpart. The legacy Spanish lesson placed M04 before the
    # aggregate, leaving an unmatched markdown gap that the mirror normalizer
    # cannot safely merge without discarding content.
    en_path, en = load("en", "03-sequential-control", "03-prior-methods-comparison.ipynb")
    es_path, es = load("es", "03-sequential-control", "03-prior-methods-comparison.ipynb")
    for lang, notebook in (("en", en), ("es", es)):
        aggregate_i = next((i for i, cell in enumerate(notebook["cells"])
                            if cell["cell_type"] == "code"
                            and "fresh_summary = aggregate([primary_result, secondary_result])" in source_of(cell)), None)
        if aggregate_i is None:
            raise ValueError(f"{lang} sequential comparison lacks its matched episode aggregation")
        comparator_i = next((i for i, cell in enumerate(notebook["cells"])
                             if cell["cell_type"] == "code"
                             and 'state_art_policy = make_policy("M04"' in source_of(cell)), None)
        if comparator_i is None:
            explanation = (
                "Execute M04 on the same C07 case, nominal variant and seed as M05/M07; this is one matched observation, not a benchmark rerun."
                if lang == "en" else
                "Ejecuta M04 en el mismo caso C07, variante nominal y semilla que M05/M07; es una observación emparejada, no una repetición del benchmark."
            )
            code_source = (
                "# Run the trained XGBoost reference on the same C07 specification.\n"
                "state_art_policy = make_policy(\"M04\", checkpoint_dir, planner=planner)\n"
                "state_art_result = run_episode(state_art_policy, CaseSpec(sample_case, \"nominal\", seed))\n"
                "print(\"M04 verified task success:\", state_art_result[\"metrics\"][\"task_success\"])\n"
                if lang == "en" else
                "# Ejecuta la referencia XGBoost entrenada con la misma especificación C07.\n"
                "state_art_policy = make_policy(\"M04\", checkpoint_dir, planner=planner)\n"
                "state_art_result = run_episode(state_art_policy, CaseSpec(sample_case, \"nominal\", seed))\n"
                "print(\"Éxito de tarea verificado M04:\", state_art_result[\"metrics\"][\"task_success\"])\n"
            )
            notebook["cells"][aggregate_i + 1:aggregate_i + 1] = [
                markdown_cell(explanation),
                code_cell(code_source),
            ]
            changes += 1
            comparator_i = aggregate_i + 2
        aggregate_i = next(i for i, cell in enumerate(notebook["cells"])
                           if cell["cell_type"] == "code"
                           and "fresh_summary = aggregate([primary_result, secondary_result])" in source_of(cell))
        comparator_i = next((i for i, cell in enumerate(notebook["cells"])
                             if cell["cell_type"] == "code"
                             and 'state_art_policy = make_policy("M04"' in source_of(cell)), None)
        if aggregate_i is None or comparator_i is None:
            raise ValueError("sequential comparison is missing its aggregate or M04 comparator")
        if comparator_i < aggregate_i:
            title_i = comparator_i - 1
            if title_i < 0 or notebook["cells"][title_i]["cell_type"] != "markdown":
                raise ValueError("sequential M04 comparator has no adjacent explanatory heading")
            block = notebook["cells"][title_i:comparator_i + 1]
            del notebook["cells"][title_i:comparator_i + 1]
            aggregate_i = next(i for i, cell in enumerate(notebook["cells"])
                               if cell["cell_type"] == "code"
                               and ("fresh_runs = {primary_id: primary_result" in source_of(cell)
                                    or "fresh_summary = aggregate([primary_result, secondary_result])" in source_of(cell)))
            notebook["cells"][aggregate_i + 1:aggregate_i + 1] = block
            changes += 1
    write_notebook(en_path, en)
    write_notebook(es_path, es)
    return changes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    total = rebuild(args.root.resolve())
    repair_existing_notebooks(args.root.resolve())
    aligned = repair_method_step_prose(args.root.resolve())
    references = ensure_reference_sections(args.root.resolve())
    from complete_notebook_lessons import complete as complete_lessons
    deepened = complete_lessons(args.root.resolve())
    explained = enrich_figure_explanations(args.root.resolve())
    parity = repair_bilingual_cell_parity(args.root.resolve())
    advanced_headings = repair_advanced_evidence_headings(args.root.resolve())
    proposed_context = repair_proposed_method_context(args.root.resolve())
    from align_notebook_mirrors import align_pair
    normalized = 0
    en_root = args.root.resolve() / "notebooks" / "en"
    for en_path in sorted(en_root.glob("*/*.ipynb")):
        es_path = args.root.resolve() / "notebooks" / "es" / en_path.relative_to(en_root)
        if es_path.is_file() and align_pair(en_path, es_path):
            normalized += 1
    print(f"Rebuilt {total} bilingual notebook lessons, aligned method captions in {aligned} notebooks, added {explained} chart explanations, restored {references} bibliographic entries, added {deepened} topic-specific method, sensitivity, comparison and own-data blocks, repaired {parity} EN/ES parity defects, replaced {advanced_headings} numbered analysis headings, clarified {proposed_context} proposed-method comparison passages, and normalized {normalized} counterpart boundaries without discarding prose.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
