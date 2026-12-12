<div align="center">

# Winter Lens

**Amplie o que está sob o cursor sem perder de vista o resto da tela.**

[![Windows x64](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-2563A6)](#primeiros-passos)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-345675)](#desenvolvimento)
[![MIT](https://img.shields.io/badge/License-MIT-16796D)](LICENSE)

**[Baixar WinterLens.exe](https://github.com/AlexWintersky/WinterLens/raw/HEAD/WinterLens.exe)** · [SHA-256](SHA256SUMS.txt) · [English](README.md)

<img src="panel.png" width="448" alt="Painel do Winter Lens com zoom de 3× e lupa de 500 × 500 pixels">

</div>

## Primeiros passos

Execute **WinterLens.exe** no Windows de 64 bits. O app inicia na bandeja do sistema e dispensa instalação e Python. Aponte para um texto pequeno e pressione <kbd>Alt</kbd> + <kbd>J</kbd>. Você pode clicar no aplicativo por baixo da lupa. Pressione o atalho novamente para desligá-la.

> **Dica** · Associe Alt + J a um botão lateral do mouse para ativar a lupa com uma mão.

| Controle | Ação |
| --- | --- |
| <kbd>Alt</kbd> + <kbd>J</kbd> | Liga ou desliga a lupa |
| <kbd>Shift</kbd> + rolagem ↑ / ↓ | Aumenta ou reduz o zoom em 0,25× com a lupa ligada |
| Clique no ícone da bandeja | Abre o painel. Executar o app outra vez também abre o painel |
| Botão direito → **Sair** | Encerra o aplicativo |

**Ampliação** ajusta o zoom entre 1,25× e 12×. **Tamanho da lupa** altera o lado do quadrado de 150 a 1.500 px em passos de 50 px. **Restaurar** recupera os valores iniciais de **3×** e **500 × 500 px**.

## Como funciona

- **Alinhamento do cursor.** Nas bordas da tela, a lupa se desloca para dentro do monitor. O cálculo da área de origem mantém o ponto ampliado sob o cursor, com a margem de arredondamento dos pixels.
- **Renderização nativa.** O Python processa eventos e coordenadas. A API Magnification do Windows amplia a imagem em uma janela que deixa os cliques passarem. Desligar a lupa interrompe o temporizador de movimento e remove o gancho do mouse.
- **Preferências locais.** O app salva apenas o zoom e o tamanho em `%LOCALAPPDATA%\WinterLens\settings.txt`. Funciona offline, sem gravar imagens da tela ou histórico de uso.

Conteúdo protegido e aplicativos em tela cheia exclusiva podem aparecer em branco. Se outro programa já usar Alt + J, libere o atalho e reinicie o Winter Lens.

## Desenvolvimento

Use Python 3.13 de 64 bits no Windows. Feche o app antes de testar ou recompilar. Execute no Prompt de Comando

```bat
git clone https://github.com/AlexWintersky/WinterLens.git
cd WinterLens
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-build.txt
python test_lens.py
compilar.cmd
```

Para rodar o código diretamente, instale apenas `requirements.txt` e execute `python winterlens.py`. Os testes cobrem bordas, monitores com coordenadas negativas, rolagem e ciclos de ativação com cursor e bandeja simulados. Confira também o mouse e a bandeja em uma sessão interativa. Pillow é opcional para recriar o ícone com `icon.py`.

## Contribuições

Ao [relatar um problema](https://github.com/AlexWintersky/WinterLens/issues), informe a versão do Windows, a escala das telas, a disposição dos monitores e como reproduzir o erro.

[Licença MIT](LICENSE) · [AlexWintersky](https://github.com/AlexWintersky)
