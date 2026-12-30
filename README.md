# Projeto — Moriya Nightmare Playtest (versão limpa)

Versão sanitizada do Projeto, pronta para um repositório GitHub. Aqui ficam apenas os scripts de operação, os modelos de configuração, a documentação e os presets de câmera.

**Não incluídos:** senhas, RCON real, SteamIDs, IPs, logs, `userdata`, `steam_cache`, addons, mapas, gamemode extraído, binários, VPKs, cache e qualquer dado de jogadores. O servidor dedicado e a coleção do Workshop precisam ser baixados novamente.

## Requisitos

- Windows 10/11 x64.
- Garry's Mod Dedicated Server (app **4020**), instalado via SteamCMD.
- Cliente do Garry's Mod instalado no host (para obter o `bin\gmad.exe` usado na sincronização).
- Python 3.10+ **com Tkinter** no host (para o sincronizador, o seletor de caminho e a interface de mods). Testado com Python 3.14.8.
- PowerShell (já vem no Windows).
- Acesso à internet/Steam para baixar a coleção e para o P2P.

Instalação de exemplo do servidor dedicado:

```bat
steamcmd +force_install_dir "C:\GModServer" +login anonymous +app_update 4020 validate
```

O caminho de instalação pode ser outro; os scripts usam caminhos relativos à própria pasta.

## Arquivos

| Arquivo | Função |
|---|---|
| `iniciar_servidor.bat` + `iniciar_servidor.ps1` | Menu gráfico: Interface, Console, Baixar/atualizar addons, Mods do servidor e Cancelar. |
| `start.bat` | Inicia o servidor no **Console** interativo, com o watcher P2P. |
| `start_ui.bat` | Inicia o servidor pela **Interface** gráfica do `srcds`, com o watcher P2P. |
| `baixar_addons.bat` | Baixa/atualiza a coleção do Workshop e sincroniza mapas/gamemodes para a GUI. Aceita `/sem-pausa` e `/limpar` (remove do cache addons que saíram da coleção). |
| `limpar_addons_ausentes.py` | Lê o log de saída do downloader (`garrysmod\data\workshop_download_last.log`), valida a contagem e apaga do cache apenas os addons que não estão mais na coleção. |
| `mods_do_servidor.bat` | Abre a interface de mods (usa `pythonw`, sem console). |
| `mods_gui.py` | Interface gráfica de mods: lista Nome, Tipo e Peso, com dois modos de atualização (sem apagar e baixar/atualizar/limpar) e Recarregar lista. |
| `p2p_watcher.ps1` | Lê o `console.log`, grava o comando P2P em `conectar.txt` e abre o pop-up. |
| `p2p_popup.ps1` | Pop-up com o comando pronto, botões Copiar e Fechar. |
| `sincronizar_gui.py` | Detecta e extrai mapas (`.bsp`/`.nav`) e gamemodes do cache do Workshop para a GUI. |
| `garrysmod\data\ca_camsdata\` | Presets de câmera do projeto (JSONs pequenos). |
| `garrysmod\cfg\server.cfg.example` | Modelo da configuração principal do servidor. |
| `platform\config\Server.vdf.example` | Modelo das opções da janela do `srcds`. |
| `garrysmod\settings\users.txt.example` | Modelo da lista de admins. |

## Instalação

1. Instale o servidor dedicado (comando acima).
2. Copie os arquivos da pasta `projeto-limpo` para a raiz da instalação, preservando a estrutura.
3. Renomeie os modelos e preencha os valores:
   - `garrysmod\cfg\server.cfg.example` → `garrysmod\cfg\server.cfg`
   - `platform\config\Server.vdf.example` → `platform\config\Server.vdf`
   - `garrysmod\settings\users.txt.example` → `garrysmod\settings\users.txt`
4. Troque **TROCAR_SENHA_DO_SERVIDOR**, **TROCAR_SENHA_RCON** e os SteamIDs de exemplo pelos seus valores reais. Use os mesmos valores de RCON no `server.cfg` e no `Server.vdf`.
5. Execute `iniciar_servidor.bat` → **Baixar / atualizar addons**. Isso baixa a coleção `Pill Caos` (`3856406780`) e sincroniza mapas/gamemodes.
6. Execute `iniciar_servidor.bat` → **Interface** ou **Console** para iniciar o servidor.

> Na primeira sincronização em outro PC, se o `gmad.exe` não for encontrado automaticamente, o script abre um seletor pedindo o executável do GMod. Escolha `gmod.exe` (ou `gmod_win64.exe`, ou o `gmad.exe` em `bin`). O caminho fica salvo em `garrysmod\data\gui_sync_config.json` e não é versionado.

## Configuração

| O quê | Onde |
|---|---|
| Nome do servidor, senha do playtest, RCON, `hide_server`, `sv_lan` | `garrysmod\cfg\server.cfg` |
| Mapa, gamemode, jogadores, RCON e Workshop ID da **Interface** | `platform\config\Server.vdf` |
| Mapa, gamemode, jogadores e coleção do **Console** | linha de comando dentro de `start.bat` |
| Lista de admins | `garrysmod\settings\users.txt` |
| Coleção do Workshop | `3856406780` (em `Server.vdf` e nos `.bat`) |

Valores usados no playtest original: `maxplayers 8`, gamemode `teraphobia`, mapa inicial `has_brutalism1`, P2P privado, servidor oculto e **sem GSLT**. A falta de GSLT não impede o P2P; só penaliza o ranking no navegador público. O servidor é anônimo e o código P2P muda a cada início.

A **Interface** lê mapa e gamemode do `platform\config\Server.vdf`; o **Console** usa os argumentos `+gamemode` e `+map` do `start.bat`. Se mudar um, ajuste o outro também.

### Mapas e gamemodes na GUI

O diálogo do `srcds` lista os mapas e gamemodes encontrados nas pastas locais. O `sincronizar_gui.py`:

- varre os addons do cache do Workshop, inclusive os antigos arquivos `legacy.bin` comprimidos com LZMA;
- detecta mapas (`.bsp`/`.nav`) em `maps/` e em `gamemodes/.../content/maps/`;
- detecta gamemodes que tenham o arquivo de metadados `<nome>.txt`;
- copia/atualiza para `garrysmod\maps` e `garrysmod\gamemodes`;
- usa `garrysmod\data\gui_sync_manifest.json` para saber o que foi gerenciado por ele e remover somente esses itens quando saírem da coleção;
- não altera os mapas/gamemodes base (`gm_construct`, `gm_flatgrass`, `base`, `sandbox`, `terrortown`);
- em conflito com um arquivo local não gerenciado, mantém o local e emite aviso.

O `baixar_addons.bat` chama o sincronizador automaticamente depois do download. No modo `/limpar`, chama também o `limpar_addons_ausentes.py` antes do sincronizador. A saída do downloader é gravada em `garrysmod\data\workshop_download_last.log` (ignorado pelo Git); o modo `/limpar` usa esse log para validar a coleção. **Feche o servidor antes de atualizar os addons.**

> A atualização pela interface abre uma janela de console do atualizador (necessária para o `srcds_console.exe` funcionar). Aguarde a operação terminar e a janela fechar; a interface fica ocupada até lá.

## Interface de mods

Abra `iniciar_servidor.bat` → **Mods do servidor (lista de addons)**, ou execute `mods_do_servidor.bat`.

- Lista os addons presentes no cache do Workshop com **Nome**, **Tipo** e **Peso** (tamanho em disco do cache de cada addon). A quantidade e o peso total mudam conforme a coleção atual.
- Clique nos cabeçalhos **Nome**, **Tipo** ou **Peso** para ordenar a lista.
- **Baixar / atualizar (sem apagar)** executa `baixar_addons.bat /sem-pausa`: baixa/atualiza a coleção, sincroniza mapas/gamemodes e depois recarrega a lista. Não remove nenhum addon do cache.
- **Baixar, atualizar e limpar** pede confirmação e executa o mesmo download com `/limpar`. Depois de o downloader terminar, o `limpar_addons_ausentes.py` lê do log de saída (`garrysmod\data\workshop_download_last.log`) os IDs que a coleção informou, valida a contagem e apaga apenas as pastas numéricas de `steam_cache\content\4000` que não estão mais na coleção. Em seguida o sincronizador retira os mapas/gamemodes extraídos que vieram desses addons.
- **Recarregar lista** apenas relê o cache sem baixar nada.
- **A interface não possui botão Remover.** A build pública do GMod monta a coleção inteira; remover um addon individual exige retirá-lo da coleção no Steam (ou usar uma build com suporte a lista individual de IDs, atualmente em preview). O botão **Baixar, atualizar e limpar** só apaga addons que já saíram da coleção.
- A limpeza não apaga addons que continuam na coleção, mapas/gamemodes base, configurações ou dados locais. Se o download falhar ou a lista da coleção não for validada, o helper aborta sem remover nada.
- O primeiro carregamento pode levar alguns segundos, pois lê (e descompacta os antigos `legacy.bin`) para descobrir nome e tipo de cada addon.

## P2P

Com o servidor rodando e conectado ao Steam, o watcher cria `conectar.txt` e mostra um pop-up com o comando:

```text
password "<senha-atual>"; connect p2p:<codigo>
```

Os jogadores precisam do GMod, da senha do playtest e do código P2P atual. O `conectar.txt` contém a senha e o código atual: não compartilhe esse arquivo fora do grupo e não o versione. O watcher espera até 10 minutos pelo código após o início.

## Segurança

- **Nunca commite** `server.cfg`, `Server.vdf`, `users.txt`, `conectar.txt`, logs, `userdata` ou `steam_cache`. O `.gitignore` já bloqueia esses caminhos; os arquivos `.example` são os únicos modelos que devem ir para o repositório.
- Logs podem conter SteamIDs, IPs, nomes de jogadores e caminhos locais. Não os publique.
- Rotacione as senhas do servidor e do RCON se elas já circularam em arquivos ou capturas. Se o RCON não for usado, desative-o.
- Os addons do Workshop executam código Lua no servidor; use apenas coleções/addons confiáveis. Eles não fazem parte deste repositório.
- O servidor fica oculto e protegido por senha, em P2P. Não abra portas no roteador nem exponha o RCON para a internet.
- Se algo sensível for commitado por engano, troque as credenciais e limpe o histórico (por exemplo, `git filter-repo`); apagar apenas no commit seguinte não resolve.

## Solução de problemas

- **“Python nao encontrado no PATH”**: instale o Python com Tkinter e marque para adicionar ao PATH, ou ajuste o PATH do sistema.
- **O seletor do GMod não aparece**: verifique se o Python tem Tkinter. Alternativamente, defina a variável de ambiente `GMOD_GMAD` apontando para o `gmad.exe`.
- **Mapas/gamemodes novos não aparecem na GUI**: rode `baixar_addons.bat` com o servidor fechado e veja se a sincronização terminou sem erro. Os arquivos finais ficam em `garrysmod\maps` e `garrysmod\gamemodes`.
- **A lista de mods demora para abrir**: o primeiro carregamento lê/descompacta addons antigos do cache; isso é normal e leva alguns segundos.
- **A interface de mods não abre**: execute `mods_do_servidor.bat` em um terminal para ver a mensagem; confirme que o Python tem Tkinter.
- **O modo limpar não removeu nada**: ele exige que o log de saída da execução atual (`garrysmod\data\workshop_download_last.log`) contenha a lista completa e coerente da coleção. Se o download falhar ou o log estiver incompleto, aborta sem apagar. Para simular sem apagar, execute `python limpar_addons_ausentes.py --dry-run`.
- **Gamemode novo não é detectado**: ele precisa ter a pasta `gamemodes\<nome>\` e o metadado `gamemodes\<nome>\<nome>.txt` dentro do addon.
- **Servidor sem mapa/gamemode**: confirme que os arquivos `.example` foram copiados/renomeados e que os valores de RCON do `server.cfg` e `Server.vdf` são iguais.
- **Sem pop-up P2P**: o watcher só funciona com o `-condebug` (já presente nos scripts) e dentro de 10 minutos após iniciar.

## Página do projeto (GitHub Pages)

A raiz do repositório tem a página em `index.html`, com o cabeçalho e um container de boas-vindas em preto e verde. Os textos exibidos ficam em `bem-vindo.json` e são renderizados por `assets/markdown.js`, um renderizador Markdown local sem dependências externas.

Para testar localmente, use a extensão **Live Server** do VS Code (botão direito no `index.html` → **Open with Live Server**) ou rode `python -m http.server 8000` na raiz do repositório e abra `http://localhost:8000/`. Os dois servem por HTTP, então o `bem-vindo.json` é carregado. Abrir `index.html` direto pelo disco (`file://`) não carrega o JSON por restrição do navegador. Para publicar: GitHub → **Settings** → **Pages** → **Deploy from a branch** → branch **main** → pasta **/(root)**. O endereço padrão fica `https://jjmagame.github.io/Steamcmd-JJMA-Server/`.

### Editando os textos em `bem-vindo.json`

- **`pageTitle`**: título da aba. **`metaDescription`**: descrição usada pela busca/compartilhamento.
- **`welcome.kicker`**: texto pequeno acima do título, com as linhas decorativas.
- **`welcome.blocks`**: lista de blocos de texto. Cada bloco aceita:
  - `markdown`: texto em Markdown — títulos (`#` a `######`), **negrito**, *itálico*, código inline, texto riscado, links `[texto](https://...)`, imagens, listas com `- ` ou `1. `, citações com `> `, blocos de código cercados por três crases e linha horizontal `---`. Cada quebra de linha vira uma quebra visual. HTML digitado no Markdown aparece como texto, não é interpretado; tabelas não são suportadas.
  - `align`: `"left"` (padrão), `"center"` ou `"right"`.
  - `color`: cor do texto; aceita cores CSS como `#a9c8b5`, `rgb(170, 200, 190)` ou `hsl(...)`.
  - `glow`: `true` liga o brilho de neon; `false` desliga. **`glowColor`** define a cor do brilho (opcional).
- **`welcome.cards`**: os cartões abaixo do texto. Campos: `eyebrow` (rótulo pequeno), `title`, `description` (aceita Markdown inline, como **negrito** e links), `label` (texto do convite), `href`, `external` (opcional) e `rainbows` (opcional). `href` pode ser um caminho relativo (como `index.html`) ou um endereço HTTPS. Use `"external": true` ou um `href` começando com `https://` para abrir em outra aba.
- **`rainbows` é individual de cada cartão**: `true` liga a borda arco-íris animada só naquele cartão; `false` ou ausente desliga. Não existe chave global — adicione `rainbows` dentro de cada objeto de `welcome.cards`. Com "reduzir movimento" ativo no sistema, a borda fica arco-íris mas sem animação.

Exemplo de bloco:

```json
{
  "markdown": "## Título\nTexto com **negrito** e [link](https://exemplo.com).",
  "align": "center",
  "color": "#a9c8b5",
  "glow": true,
  "glowColor": "#42e287"
}
```

Use JSON estrito: chaves e textos entre aspas duplas, vírgulas entre itens, sem vírgula sobrando antes de `}` ou `]`. Para várias linhas dentro de uma string, use `\n`; para parágrafos separados, `\n\n` ou um bloco para cada parágrafo. Depois de editar, faça commit/push. Para mudar o tema (fundo, verde, fontes) ou o cabeçalho, edite o CSS e o HTML no `index.html`; evite apagar `id="welcome-content"` e os scripts do final. Os links do cabeçalho (Recursos, Atualizações, Instalação e GitHub) apontam para o GitHub e podem ser alterados no bloco `<header>`.

## Observações

- Este projeto foi montado para Windows; os `.exe`, `.dll` e VPKs do GMod não estão aqui.
- O modo TERAPHOBIA é beta. No teste original, os addons `[PILL PACK] Bon The Rabbit` e `[PILL PACK] Reworked Fnaf Animatronic's` registraram erros Lua de `formTable`; isso não derrubou o servidor, mas pode afetar esses packs.
- Os addons, mapas e o conteúdo do garrysmod/Workshop pertencem a seus autores/Valve e **não são redistribuídos** neste repositório.
