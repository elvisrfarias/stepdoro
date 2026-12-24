# Stepdoro

Foco em passos pequenos (step + pomodoro), para adultos com TDAH. Junta uma lista de
tarefas divididas em passos com um cronômetro, usando ideias da terapia
cognitivo-comportamental (TCC).

![Tela inicial com o próximo passo, as tarefas e o quadro de dias](docs/inicio.png)

*As tarefas e os dias das imagens são exemplos.*

> O Stepdoro não foi testado em estudos clínicos, não faz diagnóstico e não substitui
> terapia ou medicação.

## Como funciona

1. Anote uma tarefa e divida em passos pequenos.
2. O cartão do topo mostra só o próximo passo. Escolha o tempo e clique em **Começar**.
3. Durante o foco, a tela mostra só o relógio.
4. No fim, veja o que fez, resolva o que anotou e faça uma pausa.

| Só o relógio | Passo e notas |
| --- | --- |
| ![Relógio pequeno em fundo preto, com os botões visíveis](docs/foco.png) | ![Janela com o passo atual e um campo de anotação](docs/passo-e-notas.png) |

Mexa o mouse ou aperte uma tecla para ver os botões; eles somem depois de 3 segundos:
pausar, mais 5 minutos, passo e notas, encerrar. Para usar em uma segunda tela, arraste a
janela até ela e aperte `F11`.

Também tem:

- **Prioridades:** Agora, Logo e Depois.
- **Não consigo começar:** em "Tempo e opções", ajuda a escolher uma ação de até 2 minutos.
- **Plano "se… então…":** o que fazer quando vier a distração.
- **Anotar para depois:** guarda a ideia que apareceu no meio do foco.
- **Seus dias:** um quadro com os dias em que você usou o app. Passe o mouse em um dia para
  ver o foco líquido, os pomodoros, o descanso e os itens feitos.
- **Resumo por período:** em "Ver por período", escolha as datas e compare foco e descanso
  por dia, semana ou mês.

## Instalar

Precisa de Linux com Python 3, PyGObject, GTK 4 e libadwaita 1.8 ou mais nova. Foi testado
só no Ubuntu 26.04, com GNOME. No Ubuntu:

    sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1

Na pasta do projeto:

    ./instalar.sh              # coloca no menu de aplicativos, sem sudo
    ./instalar.sh --remover    # tira do menu; as tarefas ficam

O atalho aponta para esta pasta: se mudar a pasta de lugar, rode `./instalar.sh` de novo.
Sem o atalho o GNOME não mostra as notificações.

Para abrir sem instalar: `python3 -m stepdoro`.

## Atalhos

| Tecla | Ação |
| --- | --- |
| `Ctrl+N` | Nova tarefa |
| `Ctrl+Enter` | Começar o bloco |
| `Ctrl+P` | Pausar ou continuar |
| `Ctrl+R` | Resumo por período |
| `F11` | Tela cheia (`Esc` sai) |
| `Ctrl+,` | Ajustes |
| `Ctrl+W` | Fechar |

## Ajustes

| Ajustes | Tema "Preto total" |
| --- | --- |
| ![Janela de ajustes com tema, cor, texto e relógio](docs/ajustes.png) | ![Tela inicial com fundo todo preto](docs/preto-total.png) |

Dá para mudar tema, cor, tamanho do texto, tipo de relógio (anel, barra ou só números),
tempos de foco e pausa, sons do fim do foco e da pausa, confete e lembretes. Em
Ajustes > Sistema, o Stepdoro pode abrir sozinho quando você liga o computador.

## Bloqueio de apps

Em Ajustes > Bloqueio. Vale só durante o foco:

- O app bloqueado ainda abre. O Stepdoro avisa e, 5 segundos depois, pede para ele fechar.
  Salve seu trabalho antes.
- Cada app pode ganhar mais 1 minuto, uma vez por bloco.
- O Stepdoro nunca força o fechamento, então um app pode ignorar o pedido.
- Com o bloqueio ligado, encerrar o foco leva 30 segundos, para o impulso passar. Dá para
  desistir de sair nesse tempo.
- Ligar no meio de um bloco vale assim que você fecha os ajustes.

Reconhece apps abertos pelo menu, dock, Snap, Flatpak ou terminal.

## Extensão do Firefox

Bloqueia sites. Fica em `extensao/` e funciona sozinha ou junto com o app: para isso, ligue
"Conectar à extensão do Firefox" em Ajustes > Bloqueio. A conexão não sai do computador.

Para testar: `about:debugging#/runtime/this-firefox` > "Carregar extensão temporária" >
`extensao/manifest.json`. Ela some ao reiniciar o Firefox; para ficar permanente precisa
ser assinada em addons.mozilla.org.

## Sugerir passos com IA (experimental)

Transforma uma frase ou imagem em um rascunho de passos.

    sudo apt install llama.cpp tesseract-ocr tesseract-ocr-por

Depois, em Ajustes > Assistente, baixe o modelo Qwen3.5 2B (1,3 GB, Apache 2.0) e ligue a
opção. Tudo roda no computador; o modelo sai da memória ao fechar a janela. O rascunho pode
ter erros e precisa ser conferido. Letra de mão não funciona bem.

## Seus dados

Tarefas, anotações e ajustes ficam só neste computador, em
`~/.local/share/stepdoro/dados.json`. Para fazer backup, copie esse arquivo.

## Desenvolvimento

    python3 -m unittest discover tests

| Pasta | O que tem |
| --- | --- |
| `stepdoro/` | O aplicativo |
| `extensao/` | A extensão do Firefox |
| `tests/` | Os testes |
| `docs/` | As imagens deste README |

## Licença

Copyright (C) 2026 Elvis Farias. Distribuído sob a [GPL-3.0](LICENSE): você pode usar,
estudar, modificar e distribuir, desde que as versões distribuídas continuem sob a mesma
licença e com o código disponível. Sem nenhuma garantia.
