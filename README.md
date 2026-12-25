# Stepdoro

Metas diárias de foco (pomodoro), para adultos com TDAH. Você diz quantas horas quer estudar
ou trabalhar em cada dia e o Stepdoro conta, um bloco de cada vez. O que fazer fica onde você
já organiza: uma plataforma de estudos, um caderno, outro app. Usa ideias da terapia
cognitivo-comportamental (TCC).

![Tela inicial com a meta de hoje, a semana e o quadro de dias](docs/inicio.png)

*As metas e os dias das imagens são exemplos.*

> O Stepdoro não foi testado em estudos clínicos, não faz diagnóstico e não substitui
> terapia ou medicação.

## Como funciona

1. Em **Mudar metas**, escolha as horas de cada dia da semana. 0 é folga.
2. No cartão do topo, escolha o tempo do bloco e clique em **Começar**.
3. Durante o foco, a tela mostra só o relógio.
4. No fim, veja quanto falta para a meta, resolva o que anotou e faça uma pausa.

Só conta o tempo focado: pausas ficam de fora. Se o bloco passa da meia-noite, cada dia fica
com a sua parte. O andamento é salvo a cada minuto: se o computador desligar no meio, o tempo
volta quando você abrir o app.

![Durante o foco: só o relógio, em fundo preto, com os botões visíveis](docs/foco.png)

| Fim do bloco | Conquistas |
| --- | --- |
| ![Meta batida, com a barra cheia, os pontos e a sequência](docs/fim.png) | ![Lista de conquistas com o progresso de cada uma](docs/conquistas.png) |

Mexa o mouse ou aperte uma tecla para ver os botões; eles somem depois de 3 segundos:
pausar, mais 5 minutos, notas, encerrar. Para usar em uma segunda tela, arraste a
janela até ela e aperte `F11`.

Também tem:

- **Pontos e níveis:** 1 ponto por minuto de foco, 20 por começar o dia (a partir de 2 minutos) e 50 por bater a meta.
- **Sequência:** metas batidas seguidas. Folga não quebra, e um escudo cobre um dia sem meta
  (você começa com um e ganha outro a cada 5 metas batidas, até 2).
- **Conquistas:** marcos de horas, metas e sequência. Dá para desligar pontos, sequência e
  conquistas em Ajustes > Motivação.
- **Esta semana:** uma barra por dia, cheia quando você bate a meta.
- **Não consigo começar:** ajuda a escolher uma ação de até 2 minutos.
- **Plano "se… então…":** o que fazer quando vier a distração. Escreva em Ajustes > Durante o
  foco; ele aparece nas notas.
- **Anotar para depois:** guarda a ideia que apareceu no meio do foco.
- **Seus dias:** um quadro com os dias em que você usou o app. A cor mais forte é meta batida.
  Passe o mouse em um dia para ver o foco líquido, a meta, os pomodoros e o descanso.
- **Resumo por período:** em "Ver por período", escolha as datas e compare foco e descanso
  por dia, semana ou mês.

## Instalar

Precisa de Linux com Python 3, PyGObject, GTK 4 e libadwaita 1.8 ou mais nova. Foi testado
só no Ubuntu 26.04, com GNOME. No Ubuntu:

    sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1

Na pasta do projeto:

    ./instalar.sh              # coloca no menu de aplicativos, sem sudo
    ./instalar.sh --remover    # tira do menu; seus dados ficam

O atalho aponta para esta pasta: se mudar a pasta de lugar, rode `./instalar.sh` de novo.
Sem o atalho o GNOME não mostra as notificações.

Para abrir sem instalar: `python3 -m stepdoro`.

## Atalhos

| Tecla | Ação |
| --- | --- |
| `Ctrl+Enter` | Começar o bloco |
| `Ctrl+P` | Pausar ou continuar |
| `Ctrl+R` | Resumo por período |
| `F11` | Tela cheia (`Esc` sai) |
| `Ctrl+,` | Ajustes |
| `Ctrl+W` | Fechar |

## Ajustes

| Ajustes | Tema Preto |
| --- | --- |
| ![Janela de ajustes com tema, cor, texto e relógio](docs/ajustes.png) | ![Tela inicial com fundo todo preto](docs/preto-total.png) |

São dois temas, Branco e Preto, e dez cores vivas. Dá para mudar também a meta de cada dia, tamanho do texto, tipo de relógio (anel, barra ou só números),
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

## Seus dados

Horas de foco, metas, anotações e ajustes ficam só neste computador, em
`~/.local/share/stepdoro/dados.json`. Para fazer backup, copie esse arquivo.

Até dezembro de 2026 o Stepdoro tinha tarefas. Ao abrir a versão nova, uma cópia do arquivo
antigo fica em `dados-com-tarefas.json`, na mesma pasta.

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
