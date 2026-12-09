# Releasing KRYPHRASIS

## Versão

Fonte única: `core.__version__` em `core/__init__.py`. Ao publicar uma
versão nova, atualizar também `pyproject.toml` e `buildozer.spec` para
o mesmo valor — o teste `VersionConsistencyTests` falha se divergirem.

## Publicar uma release

1. Garantir árvore limpa, CI verde em `main`.
2. Criar e enviar a tag (ex.: `v1.3.0`):

   ```bash
   git tag v1.3.0
   git push origin v1.3.0
   ```

3. O workflow **Release** (`.github/workflows/release.yml`) corre:
   `verify` (lint + mypy + testes headless/UI) → build Android
   (Buildozer) e desktop (PyInstaller em Linux/Windows) →
   publica a GitHub Release com os artefactos anexados.
4. Manualmente, o mesmo workflow pode ser disparado pela página
   Actions (`workflow_dispatch`) — produz artefactos sem Release.

## Assinatura Android (opcional)

Sem secrets, o workflow produz um APK **debug** (útil para testes
internos; não publicável em lojas). Para um APK release assinado,
definir em *Settings → Secrets and variables → Actions*:

| Secret | Valor |
|---|---|
| `KEYSTORE_BASE64` | keystore em base64 (`base64 -w0 release.keystore`) |
| `KEYSTORE_ALIAS` | alias da chave |
| `KEYSTORE_PASSWORD` | password da keystore |
| `KEY_ALIAS_PASSWORD` | password da chave |

Com os quatro definidos, o workflow usa `buildozer android release`
com as variáveis `P4A_RELEASE_*` do python-for-android. **Guardar a
keystore fora do GitHub** (gestor de passwords/disco seguro): perdê-la
significa não poder atualizar a app instalada pelos utilizadores.
