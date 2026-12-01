# RÍO E04 R010 — procedimiento reproducible de compatibilidad runtime/rueda
Estado: APRENDIZAJE APLICADO EN EXPERIMENTO AISLADO; NO CERTIFICACIÓN CRIPTOGRÁFICA.

## Diagnóstico causal
1. Fijar identidad de repositorio, ID `1440005158`, commit `9efb59c2c654d120eec47b6c70d1d8b20cf3ce70`, tree `4ab1e36e9d3f23c0ae8983477ad938954efd150f` y manifiesto. Nunca reusar un resultado de R008/R009 como nueva ejecución.
2. Leer cláusulas de `README.md`, `model/MODEL_CARD.md`, `model/requirements-cpu.txt`, `scripts/run_strict_tests.py`, H00 y CI Cero V3 en el commit fijo. Distinguir compatibilidad de sintaxis del motor principal frente a la instalación del runtime opcional neuronal.
3. Capturar Python microversión, ABI cp310, arquitectura linux-x86_64, herramienta `uv 0.13.9`, índice de distribución, requisito exacto y resultado del resolvedor.
4. En virtualenv descartable, SIN cambiar `model/requirements-cpu.txt`:
   - `uv python install 3.10`
   - `uv venv --python 3.10 /tmp/r010/py310`
   - `uv pip install --dry-run --python /tmp/r010/py310/bin/python --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'`
   - Resultado OBSERVADO: resolución fallida; el índice ofrece cp311–cp315 para esa versión, no cp310.
5. Evaluar alternativas como HIPÓTESIS, nunca como cumplimiento del pin original:
   - `uv pip install --dry-run --python /tmp/r010/py310/bin/python --index-url https://download.pytorch.org/whl/cpu 'torch==2.9.1+cpu'` → resolución PASS.
   - `uv pip install --python /tmp/r010/py310/bin/python --index-url https://download.pytorch.org/whl/cpu 'torch==2.9.1+cpu'` → instalación PASS.
   - Clonar SOLO en la sesión experimental y verificar `git rev-parse HEAD`, `HEAD^{tree}` y worktree limpio.
   - `PYTHONDONTWRITEBYTECODE=1 /tmp/r010/py310/bin/python -B scripts/run_strict_tests.py` → 254/254 PASS, 0 SKIP, exit=0 en esa dependencia alternativa.
6. Registrar hashes de las salidas y dependencia. Log alternativo sin cambios de código, SHA-256 `17bee9988be2182a71edd7e9b20a03d40200d67c5ff398404223cbdf703c5c31`.
7. Clasificar por capa: `INCOMPATIBLE_WHEEL_ABI` no es `SOURCE_CODE_TEST_FAILURE`; `ALTERNATIVE_PIN_PASS` no es `DECLARED_PIN_PASS`; `11_SKIPPED` nunca es `0_SKIPPED`.
8. Reconciliar aplicabilidad contractual ANTES de cambiar una política. Si la suite estricta PyTorch bajo 3.10 no está exigida, mantenerla NO PASSED/OUT_OF_SCOPE_POSSIBLE_PENDING_AUTHORIZED_DECISION; evaluar la compatibilidad del core por separado. Si es obligatoria, proponer cambio versionado de requisito a E03, revisar seguridad de PyTorch alternativo, regenerar freeze, ejecutar todas las suites y obtener readback nuevo.
9. Vincular prueba a SHA candidato, SHA tree, digest del archivo de requisitos, versión CPU torch, versión exacta de Python, los logs y una firma de runner acreditado externamente. Sin registro de clave, nonce y revocación: `HOLD`.
10. Una comprobación de bytes/ZIP/CRC/sha no demuestra veracidad ni identidad del ejecutor. Conservar `REVIEW` de formatos excluidos y `H08` externo abierto; no simular los gates por inferencia.

## Aplicación acreditada en R010
- Sandbox efímero `sbx_yeSRKRxRerEs4GHKtLWnRXCoJM2x`.
- Candidate SHA/Tree confirmados en Git; worktree limpio antes y después.
- Resolver: 2.15.0+cpu FAIL cp310; 2.9.1+cpu PASS; 2.8.0+cpu PASS sin instalación.
- Suite nueva con PyTorch 2.9.1+cpu: 254/254, cero omisiones, sin mutar el candidato.
- Persistencia: `R010_PY310_EXPERIMENTAL_RESOLUTION.json` y `PY310_TORCH291_STRICT_LOG.gz.b64`.
- Alcance epistemológico: experimento de compatibilidad. NI sustitución del pin 2.15 NI firma de runner NI certificación del candidato.

## Condición de cierre de un sucesor
Propuesta normativa o de cambio de dependencia aprobada + commit/tree nuevo cuando proceda + suite fresca exacta + cobertura de scanner o aceptación por autoridad + evaluación externa/aplicabilidad de H08 + firma del runner con registro independiente y revocación + readback. No reescribir el recibo previo: agregar adenda de corrección.
