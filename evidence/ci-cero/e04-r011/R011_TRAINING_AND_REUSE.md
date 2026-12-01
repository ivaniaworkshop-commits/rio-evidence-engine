# RÍO · E04 · R011 — Entrenamiento y método reutilizable

**Evidencia y clasificación:** R011 es una ejecución real, aislada, con `FORMAT_AWARE_CHECKER_TESTED`; NO es una nueva suite H00 de 254 pruebas, una revisión semántica independiente ni un certificado criptográfico.

## Identidad fijada
Repositorio `ivaniaworkshop-commits/rio-evidence-engine`, ID `1440005158`. Candidato `9efb59c2c654d120eec47b6c70d1d8b20cf3ce70`; tree `4ab1e36e9d3f23c0ae8983477ad938954efd150f`; manifiesto SHA-256 `96707afc30641d596a2aa8b80740200f827e6602c2c3e11012a265d6a2045b02`. Checker versión `RIO_E04_R011_FORMAT_AWARE/1.0`, SHA-256 `4f5a2128b9652ebe355cfc476a4f213e2d9496395284a1106ce5f3ebe36ecc5f`.

## Procedimiento REPRODUCIBLE
1. Materializar el repositorio público en dos árboles separados: un checkout inmutable de `9efb59c2...`, y otro checkout de `rio/e04-r011-format-aware-runner-evidence-20261201`. Nunca aplicar el checker al código del candidato; ejecutar desde la rama de evidencia y pasar el directorio del candidato como `--root`.
2. Fijar CPython 3.12.16, `torch==2.15.0+cpu` desde `model/requirements-cpu.txt`. Verificar `git rev-parse HEAD`, `HEAD^{tree}` y `git status --porcelain` del candidato, el digest del manifiesto y el hash del checker.
3. Desactivar red antes de ejecutar: en R011 el Sandbox Vercel estuvo en política `deny-all` para la comprobación final.
4. Ejecutar, fuera del árbol candidato:
   ```sh
   python -B /path/evidence/tools/ci/r011_format_aware_checker.py \
     --root /path/candidate \
     --out /tmp/r011-format-report.json
   RIO_R011_CHECKER_DIR=/path/evidence/tools/ci \
   RIO_R011_CANDIDATE_ROOT=/path/candidate \
   RIO_R011_REPORT_PATH=/tmp/r011-format-report.json \
   python -B -m unittest -v /path/evidence/tests/test_r011_format_aware.py
   ```
   No ejecutar `torch.load` sin `weights_only=True`. El checker hace preflight de SHA para los 7 archivos ANTES de invocar al worker restringido; limita miembros ZIP, opcodes pickle, tamaños, tiempo, CPU, descompresión y dimensiones de tensor.
5. Interpretar por separado `R011.format_gate=PASS_7_OF_7_SCOPE_PINNED`, `R007=REVIEW_7_OF_7_UNCHANGED`, y `CI_CERO_CERTIFICATION=HOLD`. Un PASS de formato no cambia el resultado del scanner.
6. Persistir fuente, pruebas, reporte, stdout, stderr, bytes y hashes. Leer desde GitHub de nuevo, comparar tamaño, Git blob y hashes locales. No inferir una firma de un hash.
7. Solo con una resolución normativa firmada por autoridad y una identidad criptográfica del runner acreditada podría promoverse la aceptabilidad de la cobertura; no borrar el REVIEW previo.

## Entrenamiento observado
- **Error de frontera 1:** la primera implementación aplicó el límite de 8 KiB por línea al manifiesto completo (32 KiB). Corregido separando el parser de registros JSONL del documento de manifiesto.
- **Error de semántica 2:** el catálogo real contiene topología `independent_tests`; no `chain` en la matriz de 128 casos. Se recuperó el catálogo antes de ampliar el allowlist.
- **Error de procedencia 3:** las 64 entradas negativas de extracción usan `AUTHORED_SYNTHETIC_NEGATIVE`, en vez de la etiqueta de las 360 entradas positivas. Se tipó según `kind`.
- **Error de excepción 4:** `pickletools.UnpicklingError` no existe; se corrigió a `pickle.UnpicklingError` en el manejo de ZIP/pickle, sin abrir carga arbitraria.
- **Errores del primer banco adversarial:** 2 FAIL y 6 ERROR de expectativas/manejo, detectados antes de aprobar. Corregidos; la ejecución final regresó `44/44 PASS`, código 0. No se promovieron errores históricos como PASS.
- **Fortalecimiento final:** no se carga ningún checkpoint si uno de los siete SHA falla; se niegan también repositorio origen falso, commit, tree, estado sucio, rutas simbólicas y manifiesto discrepante.
- **Prueba de reutilización nueva:** `test_35_new_corpus_case_reuse_not_candidate` ejercita un caso JSONL `TEXT-999` generado separadamente. El método valida el esquema pero su hash no coincide con el candidato, así que NO entra en su certificación.

## Evidencia observada final
Python `3.12.16`, PyTorch `2.15.0+cpu`, 7 archivos de formato PASS, 44 casos adversariales PASS, 0 errores, 0 omisiones, con `deny-all`. Salidas originales: `FORMAT_AWARE_RUN_REPORT.json`, `FORMAT_AWARE_RAW_STDOUT.log`, `FORMAT_AWARE_44_ADVERSARIAL.log`. SHA-256: reporte `2c9455593facffb3dc892e76d9cc1b0d04a8da62d5189107146a937ea5ce3c98`; log pruebas `c356729bfaaff580a9f43786684d2fd17e91779c85886787852eb8c4bff3091e`.

## Deuda y no equivalencias
`R007_REVIEW != R011_PASS`; `HASH != SEMANTIC_TRUTH`; `R023_TEST_REPLAY != RUNNER_ATTESTATION`; `R031_HMAC_LOCAL != INDEPENDENT_HOST_IDENTITY`; `E06_NOT_RETRIEVED != H08_NOT_APPLICABLE`; `SIGNED_INTENT != OWNER_APPROVAL`; `FORMAT_PASS != CI_CERTIFICATION`.

**Cierre técnico:** método implementado, aplicado y probado. **Cierre normativo/criptográfico:** pendiente. **Publicación:** DENY.
