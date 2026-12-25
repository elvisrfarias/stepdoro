# Stepdoro

[English](README.md) · **Português**

Um relógio de foco tranquilo para Linux, feito para adultos com TDAH. Você diz quantas horas quer
estudar ou trabalhar em cada dia, e o Stepdoro conta, um bloco de cada vez.

![Tela inicial com a meta de hoje, a semana e o quadro de dias](docs/pt/home.png)

*As metas e os dias das imagens são exemplos.*

O app está em **português e inglês**. Ele segue o idioma do computador, e dá para trocar em
Ajustes > Aparência.

## Por que mais um pomodoro?

Muitos apps de foco pedem bastante planejamento antes de começar. O Stepdoro não tem lista de
tarefas: elas ficam onde você já organiza. Ele cuida das partes que costumam ser difíceis com
TDAH:

- **Começar.** Travou? "Não consigo começar" ajuda a escolher uma ação de até 2 minutos.
- **Continuar.** Durante o bloco, a tela mostra só o relógio. Apareceu uma ideia? Anote e volte.
- **Voltar.** Depois de 3 dias ou mais sem foco, o app oferece uma meta menor, só para aquele dia.

Usa ideias da terapia cognitivo-comportamental (TCC). Funciona sem internet, sem conta e sem
anúncios.

> O Stepdoro não foi testado em estudos clínicos, não faz diagnóstico e não substitui
> terapia ou medicação.

## Como funciona

1. Em **Mudar metas**, escolha as horas de cada dia da semana. 0 é folga.
2. No cartão do topo, escreva no que vai focar (se quiser), escolha o tempo do bloco e clique
   em **Começar**.
3. Durante o foco, a tela mostra só o relógio.
4. No fim, diga se deu certo, veja quanto falta para a meta, resolva o que anotou e faça uma
   pausa.

Só conta o tempo focado: pausas ficam de fora. Se o bloco passa da meia-noite, cada dia fica
com a sua parte. O andamento é salvo a cada minuto: se o computador desligar no meio, o tempo
volta quando você abrir o app.

![Durante o foco: só o relógio, com os botões visíveis](docs/pt/focus.png)

| Fim do bloco | Conquistas |
| --- | --- |
| ![Meta batida, com a barra cheia, os pontos e a sequência](docs/pt/done.png) | ![Lista de conquistas com o progresso de cada uma](docs/pt/achievements.png) |

Mexa o mouse ou aperte uma tecla para ver os botões; eles somem depois de 3 segundos:
pausar, mais 5 minutos, notas, encerrar. Para usar em uma segunda tela, arraste a
janela até ela e aperte `F11`.

Também tem:

- **Pontos e níveis:** 1 ponto por minuto de foco, 20 por começar o dia (a partir de
  2 minutos) e 50 por bater a meta.
- **Sequência:** metas batidas seguidas. Folga não quebra, e um escudo cobre um dia sem meta
  (você começa com um e ganha outro a cada 5 metas batidas, até 2).
- **Conquistas:** marcos de horas, metas e sequência. Dá para desligar pontos, sequência e
  conquistas em Ajustes > Motivação.
- **Mensagens de incentivo:** ao completar um bloco, um elogio diferente do anterior, como
  "Mandou bem! 👏" ou "Foco de respeito! 🎯". Ao passar de 25%, 50%, 75% e 100% da meta, o app
  comemora o marco: "Metade da meta! 💪". Durante o foco, a tela continua só com o relógio.
- **No que vou focar?:** um alvo para o bloco, sem virar lista de tarefas. No fim, responda se
  deu certo: "Sim" limpa o campo; "Em parte" e "Não" o deixam pronto para o próximo bloco. Não
  fica salvo.
- **Lembrete para começar:** em Ajustes > Sistema, escolha um horário para cada dia da semana. A
  notificação chega mesmo com o app fechado e tem o botão "Só 5 minutos". Não avisa em dia de
  folga, com a meta batida, nem durante o foco ou a pausa.
- **+10 min no embalo:** no fim do bloco, continue sem pausa. Soma o foco, sem contar outro
  pomodoro.
- **Volta sem culpa:** depois de 3 dias ou mais sem foco, o app oferece uma meta menor, só para
  aquele dia.
- **Esta semana:** uma barra por dia, cheia quando você bate a meta.
- **Não consigo começar:** ajuda a escolher uma ação de até 2 minutos.
- **Plano "se… então…":** o que fazer quando vier a distração. Escreva em Ajustes > Durante o
  foco; ele aparece nas notas.
- **Anotar para depois:** guarda a ideia que apareceu no meio do foco.
- **Seus dias:** um quadro com os dias em que você usou o app. A cor mais forte é meta batida.
  Passe o mouse em um dia para ver o foco líquido, a meta, os pomodoros e o descanso.
- **Resumo por período:** em "Ver por período", escolha as datas e compare foco e descanso
  por dia, semana ou mês. O gráfico "Seus horários" mostra em que horas você mais foca.

![Resumo por período, com um gráfico por semana e outro por hora do dia](docs/pt/summary.png)

## Instalar

### Flatpak: na maioria das distros

Para computadores Intel ou AMD de 64 bits com [Flatpak](https://flatpak.org/setup/). Baixe o
`stepdoro.flatpak` da
[versão mais recente](https://github.com/elvisrfarias/stepdoro/releases/latest) e, na pasta do
arquivo:

    flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install --user ./stepdoro.flatpak

Na primeira vez ele também baixa a base do GNOME, que é grande. Para atualizar, baixe e instale a
versão nova.

Por enquanto, o pacote só foi testado no Ubuntu 26.04. Se usar outra distro,
[conte como foi](https://github.com/elvisrfarias/stepdoro/issues).

### Pelo código: com todos os recursos

Precisa de Python 3, PyGObject, GTK 4 e libadwaita 1.8 ou mais nova. No Ubuntu 26.04:

    sudo apt install git python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
    git clone https://github.com/elvisrfarias/stepdoro.git
    cd stepdoro
    ./instalar.sh              # coloca no menu de aplicativos, sem sudo
    ./instalar.sh --remover    # tira do menu; seus dados ficam

O atalho aponta para esta pasta: se mudar a pasta de lugar, rode `./instalar.sh` de novo.
Sem o atalho o GNOME não mostra as notificações.

### Qual escolher?

| | Flatpak | Pelo código |
| --- | --- | --- |
| Relógio, metas, histórico, backup | Sim | Sim |
| Bloqueio de apps | Não | Sim |
| Lembrete com o app fechado | Não | Sim, com systemd |
| Abrir ao ligar o computador | Não | Sim |

O Flatpak isola o app do resto do sistema; por isso esses recursos ficam de fora.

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
| ![Janela de ajustes com idioma, tema, cor, texto e relógio](docs/pt/settings.png) | ![Tela inicial com fundo todo preto](docs/pt/black.png) |

São dois temas, Branco e Preto, e dez cores vivas. Dá para mudar também a meta de cada dia, o
tamanho do texto, o tipo de relógio (anel, barra ou só números), os tempos de foco e pausa, os
sons do fim do foco e da pausa, o confete e os lembretes. Em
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

## Seus dados

Tudo fica só no seu computador. O Stepdoro não envia nada pela internet.

- Pelo código: `~/.local/share/stepdoro/dados.json`
- Flatpak: `~/.var/app/io.github.stepdoro.Stepdoro/data/stepdoro/dados.json`

Em Ajustes > Seus dados, **Exportar backup** salva tudo em um arquivo, que você pode guardar em
um pendrive ou na nuvem. **Restaurar backup** troca os dados atuais pelos do arquivo e guarda
antes uma cópia deles, `antes-de-restaurar-….json`, na mesma pasta. O arquivo não tem senha:
quem o abrir consegue ler suas anotações.

Até dezembro de 2026 o Stepdoro tinha tarefas. Ao abrir a versão nova, uma cópia do arquivo
antigo fica em `dados-com-tarefas.json`, na mesma pasta.

## Participar

Problemas e ideias são bem-vindos em
[Issues](https://github.com/elvisrfarias/stepdoro/issues), em português ou inglês. Para problemas,
diga qual é a sua distro e como instalou o app.

Para abrir sem instalar e para rodar os testes:

    python3 -m stepdoro
    python3 -m unittest discover tests

| Pasta | O que tem |
| --- | --- |
| `stepdoro/` | O aplicativo |
| `flatpak/` | A receita do pacote Flatpak |
| `tests/` | Os testes, que o GitHub roda a cada envio |
| `data/` | O ícone e o programa que gera os sons |
| `docs/` | As imagens destas páginas |

Para acrescentar um idioma, copie `stepdoro/en.py`, traduza os valores e inclua-o em `LANGUAGES`,
em `stepdoro/i18n.py`, e nas opções de idioma de `stepdoro/core.py` e `stepdoro/prefs.py`. Os
testes acusam qualquer texto sem tradução em inglês.

## Licença

Copyright (C) 2026 Elvis Farias. Distribuído sob a [GPL-3.0](LICENSE): você pode usar,
estudar, modificar e distribuir, desde que as versões distribuídas continuem sob a mesma
licença e com o código disponível. Sem nenhuma garantia.
