# vault-lint

Linter para bases de conocimiento en Markdown en las que escriben varios agentes de IA
(Claude Code, Codex, …) y personas. Comprueba lo que nadie ve al escribir una nota:
frontmatter ausente, **pendientes sin revisar desde hace semanas**, **índices que
crecieron más de lo que el agente carga**, notas que ningún índice menciona y enlaces rotos.

Sin dependencias, Python ≥ 3.11, lo bastante rápido para un hook de pre-commit.
English: [README.md](README.md).

## Para qué

Una memoria de agente suele ser una carpeta de notas más un índice (`MEMORY.md`) que el
agente lee primero. Claude Code, por ejemplo, carga solo las primeras 200 líneas / 25 KB
de ese archivo: lo que pasa del límite se pierde **en silencio**. Mientras tanto las notas
se desordenan: nadie las indexa, los pendientes se pudren, los enlaces apuntan a archivos
renombrados.

## Instalación y uso

```bash
uvx vault-lint ruta/al/vault        # sin instalar (uv)
pipx run vault-lint ruta/al/vault   # o con pipx
pip install vault-lint              # o en un entorno
```

El paquete de PyPI y el comando se llaman `vault-lint`; el repositorio, `agent-vault-lint`.
Para ejecutarlo desde el código fuente:

```bash
uvx --from . vault-lint ruta/al/vault   # desde un clon local, sin instalar
pip install .                           # desde un clon local, en un entorno
uvx --from git+https://github.com/OrtaMarco/agent-vault-lint vault-lint ruta/al/vault   # sin clonar
```

Código de salida: `0` limpio, `1` hallazgos con severidad ≥ `--fail-on` (por defecto
`error`), `2` error de uso o de configuración. Formatos: `--format human|json|github`.
`--brief` imprime solo totales y los primeros errores (pensado para hooks).

## Convención

Cada nota lleva frontmatter con `name` (igual al nombre del archivo), `description` y,
bajo `metadata:`, `type`, y opcionalmente `status` y `reviewed` (fecha ISO de la última
vez que alguien comprobó que sigue siendo cierta). Cada nota debe aparecer en un índice
(`MEMORY.md` / `INDEX-*.md`) con una línea `- [Título](nota.md) — gancho`; ⏳ marca un
pendiente y ✅ uno cerrado, y deben coincidir con `status`.

La tabla de reglas está en [README.md](README.md#the-convention-it-checks-all-configurable).
Todo es configurable en `vault-lint.toml` (globs, tipos y estados permitidos, días de
caducidad, presupuesto del índice, severidad por regla): ver
[`examples/vault-lint.toml`](examples/vault-lint.toml).

Los wikilinks rotos son un aviso, no un fallo, a propósito: un enlace a una nota que aún
no existe marca algo por escribir. Los enlaces dentro de bloques de código se ignoran.

## pre-commit y CI

- pre-commit: hook `vault-lint` (ver README en inglés) o
  [`examples/git-hook-pre-commit`](examples/git-hook-pre-commit).
- GitHub Actions: [`examples/github-action.yml`](examples/github-action.yml).

## Licencia

MIT © Marco Orta
