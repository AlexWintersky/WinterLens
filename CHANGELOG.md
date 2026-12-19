# Winter Lens · Changelog

## 1.2.2 — 2026-12-18

- **English** — Winter Lens now listens for mouse events only while Shift is held for zoom. A separate thread handles shortcuts and wheel input so a slow frame is less likely to delay controls in games. Moving the lens no longer requests a resize when its size stays the same.
- **Português** — O Winter Lens agora monitora eventos do mouse apenas enquanto você segura Shift para ajustar o zoom. Uma thread separada processa os atalhos e a roda do mouse para reduzir o atraso nos controles dos jogos quando um quadro demora a aparecer. Ao mover a lupa, o aplicativo evita redimensioná-la se o tamanho continua igual.

## 1.2.1 · 2026-12-18

- **English** · With the lens on, Win + Shift + S and Print Screen briefly replace the live overlay with a still image of the same area, including the frame and optional marker. Ctrl + Alt + S prepares the lens before launching Snipping Tool. The tray menu also offers a three-second delay. Winter Lens keeps the temporary image in memory and discards it on selection, cancellation or after 20 seconds. Protected content may remain blank.
- **Português** · Com a lupa ligada, Win + Shift + S e Print Screen trocam temporariamente a ampliação ao vivo por uma imagem da mesma área, com a borda e a mira opcional. Ctrl + Alt + S prepara a lupa antes de abrir a Ferramenta de Captura. A bandeja oferece um atraso de três segundos. O Winter Lens mantém a imagem temporária na memória e a descarta ao selecionar, cancelar ou após 20 segundos. Conteúdo protegido pode continuar em branco.

## 1.2 · 2026-12-15

### English

- **Optional marker.** Off by default. Choose a dot, cross, ring, ring with dot, open cross or diamond. Preview size, color and opacity before turning on the lens.
- **Two positions.** Click point shows the magnified location of the actual pointer, including near the edges of another display. Lens center stays at the geometric center. Neither mode redirects clicks.
- **Custom image.** Load PNG, JPEG or BMP, up to 16 MiB and 16 megapixels. Transparent PNGs work best. Keep the original colors or apply a tint. Only a resized copy is kept locally, so the original can be moved.

### Português

- **Mira opcional.** Desligada por padrão. Escolha ponto, cruz, anel, anel com ponto, cruz aberta ou losango. A prévia mostra tamanho, cor e opacidade antes de ligar a lupa.
- **Duas posições.** Ponto de clique indica a posição ampliada do cursor, inclusive nas bordas de outra tela. Centro da lupa fica no centro geométrico. Os cliques continuam no local original do mouse.
- **Imagem personalizada.** Importe PNG, JPEG ou BMP de até 16 MiB e 16 megapixels. Prefira PNG transparente. Mantenha as cores originais ou aplique uma cor. O app guarda uma cópia reduzida localmente e dispensa o original depois da importação.

## 1.1.1 · 2026-12-14

- **English** · Fixed a frozen image when the pointer stopped moving during games or videos. Both floating and locked lenses now refresh continuously while active. Turning the lens off stops the refresh timer.
- **Português** · Corrigido o congelamento da imagem com o mouse parado em jogos e vídeos. A lupa fixa e a móvel atualizam a imagem continuamente enquanto estão ligadas. Desligar a lupa interrompe o temporizador.

## 1.1 · 2026-12-12

### English

- **Custom shortcuts.** Click either shortcut and press a new combination. Use Ctrl or Alt with a letter, number or navigation key, optionally with Shift. Function keys also work on their own, except F12. Esc cancels. An unavailable shortcut leaves the previous binding intact.
- **Lock on screen.** Alt + K switches between following the pointer and staying at a chosen position. The magnified content follows the pointer in both modes. Alt + J still turns magnification on or off.
- **Display and position.** Choose an attached monitor, then one of nine anchors or a custom X/Y position. Coordinates refer to the upper-left corner of the lens frame in desktop pixels. Negative values work on displays to the left or above the primary screen. Press Enter to apply each field.
- **Adaptive layout.** The settings panel adapts to the available work area and DPI. If a selected monitor disconnects, the lens falls back to the primary screen.
- **Language and preferences.** English is the default. Switch to Brazilian Portuguese from the panel. Version 1.1 reads your previous zoom and lens size and remembers the new settings locally.

### Português

- **Atalhos personalizáveis.** Clique no atalho e pressione a nova combinação. Use Ctrl ou Alt com letra, número ou tecla de navegação, com Shift opcional. As teclas de função também funcionam sozinhas, exceto F12. Esc cancela. Se houver conflito, o atalho anterior continua válido.
- **Fixar na tela.** Alt + K alterna entre seguir o cursor e manter a lupa em uma posição fixa. Nos dois modos, o conteúdo ampliado acompanha o cursor. Alt + J liga ou desliga a lupa.
- **Monitor e posição.** Selecione uma tela e escolha uma das nove âncoras ou digite X e Y. Os valores indicam o canto superior esquerdo da moldura em pixels da área de trabalho. Telas à esquerda ou acima da principal aceitam valores negativos. Pressione Enter para aplicar cada campo.
- **Layout adaptável.** O painel se adapta à área disponível e à escala da tela. Se o monitor selecionado for desconectado, a lupa passa para o principal.
- **Idioma e preferências.** O app inicia em inglês. O painel permite mudar para português do Brasil. A versão 1.1 preserva a ampliação e o tamanho da versão anterior e salva os novos ajustes localmente.

## 1.0

- Initial Windows release with a tray icon, a cursor-following lens and Shift + wheel zoom.
- Primeira versão para Windows com ícone na bandeja, lupa que segue o cursor e zoom por Shift + rolagem.
