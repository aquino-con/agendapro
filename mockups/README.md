# AgendaPro — Telas para aprovação (etapa 1)

> **Status:** aguardando sua aprovação antes de iniciar a codificação do software.
> **Tema:** claro (light) — nenhuma cor escura de fundo, conforme solicitado.
> **Idioma:** interface 100% em português do Brasil.

---

## 1. Como visualizar

| Arquivo | O que é |
|---|---|
| `mockups/preview.html` | Galeria com as 9 telas na ordem de uso (abra no navegador) |
| `mockups/svg/*.svg` | Telas vetoriais, 1440 × 900 (abrem em qualquer navegador) |
| `mockups/png/*.png` | Mesmas telas em imagem, para colar em e-mail/WhatsApp |
| `mockups/build_svgs.py` | Gerador das telas (mudou o layout? rode e tudo é regerado) |

Para regerar tudo: `python mockups/build_svgs.py`

---

## 2. Telas entregues

| # | Tela | Objetivo |
|---|---|---|
| 01 | **Login** | Acesso por e-mail/senha, Google, ou "modo somente local" (sem internet) |
| 02 | **Dashboard** | KPIs do dia, agenda de hoje, ocupação da semana e alertas inteligentes |
| 03 | **Agenda semanal** | Grade Seg–Sáb, 08h–19h, blocos coloridos por serviço, linha do "agora" |
| 04 | **Agendamentos** | Lista com filtros por status, valores e exportação CSV |
| 05 | **Novo agendamento** | Fluxo em 4 passos: cliente → serviço → data/hora → confirmação |
| 06 | **Clientes** | Lista + ficha lateral com histórico, total gasto e ticket médio |
| 07 | **Financeiro** | Receitas x despesas, formas de pagamento, lançamentos e metas |
| 08 | **Relatórios** | Evolução de atendimentos, mix de serviços e desempenho da equipe |
| 09 | **Configurações** | Dados da empresa, banco SQLite local, backup e integrações de internet |

---

## 3. Paleta de cores (tema claro)

| Uso | Hex |
|---|---|
| Fundo da aplicação | `#F6F8FB` |
| Cartões / sidebar | `#FFFFFF` |
| Bordas e divisores | `#E3E8EF` |
| Texto principal | `#16202C` |
| Texto secundário | `#5A6B7D` |
| Azul (ação principal) | `#2563EB` |
| Verde (confirmado / receita) | `#0F9D58` |
| Âmbar (pendente / atenção) | `#C97A00` |
| Vermelho (cancelado / despesa) | `#D93B3B` |
| Roxo (VIP / coloração) | `#6D4AFF` |
| Teal (serviços diversos) | `#0E8C99` |

Tipografia: **Segoe UI** (nativa do Windows) com fallback Inter/Arial.
Nada de fundo escuro em nenhuma tela — inclusive tooltips e menus suspensos.

---

## 4. Decisões de UX já embutidas nos mockups

1. **Lembretes e sincronização aparecem sempre na sidebar** — o profissional sabe na hora se está online ou não.
2. **Status por cor + texto** (nunca só cor) — acessível para daltônicos.
3. **"Modo somente local" no login** — o sistema é útil sem internet desde o primeiro segundo.
4. **Campos grandes e alvos de toque de 36–44 px** — pensado para balcão e tablet.
5. **Valores sempre visíveis** no agendamento — evita erro de cobrança na finalização.
6. **Bloco de almoço já reservado na grade** — evita agendamento em horário de pausa.

---

## 5. Próximas etapas (após sua aprovação)

### 5.1 Arquitetura técnica prevista

```
agenda_py/
├─ app/
│  ├─ main.py            # janela principal (PySide6/Qt) ou webview
│  ├─ db/                # camada de dados SQLite (repositórios + migrações)
│  ├─ domain/            # regras de negócio (agenda, conflitos, financeiro)
│  ├─ services/          # lembretes, backup, sincronização, relatórios
│  └─ ui/                # telas e componentes visuais
├─ tests/                # testes automatizados das regras críticas
├─ scripts/build_exe.py  # empacotamento com PyInstaller
└─ dados/agenda.db       # banco local criado no primeiro uso
```

### 5.2 Banco de dados (SQLite, escalável)

- Tabelas: `clientes`, `profissionais`, `servicos`, `agendamentos`, `atendimentos_itens`,
  `pagamentos`, `despesas`, `horarios_funcionamento`, `bloqueios`, `lembretes`, `usuarios`,
  `sync_fila`, `auditoria`.
- Índices em `agendamentos(data_inicio, profissional_id)`, `clientes(telefone)`,
  `pagamentos(data)` — consultas rápidas mesmo com centenas de milhares de registros.
- `PRAGMA journal_mode=WAL` + `foreign_keys=ON` + migrações versionadas (`user_version`).
- Fila de sincronização (`sync_fila`) para quando a internet voltar.

### 5.3 Internet (opcional, nunca obrigatória)

- Google Agenda (2 vias), WhatsApp Business (lembretes), backup em nuvem (Drive/S3),
  Pix (cobrança/sinal). Tudo desligável; o app continua 100% funcional offline.

### 5.4 Empacotamento `.exe`

- PyInstaller em modo `--onefile` com ícone, gerando `AgendaPro.exe` portátil
  (sem instalação, banco criado ao lado do executável).
- Script `scripts/build_exe.py` deixa o build em um comando.

---

## 6. O que preciso confirmar com você

- [ ] **Layout geral** das 9 telas está aprovado?
- [ ] **Paleta azul** como cor principal — ou prefere verde/roxo/teal como destaque?
- [ ] **Nome do produto**: manter *AgendaPro* ou usar outro?
- [ ] **Tipo de negócio** de exemplo (hoje: salão/barbearia). Manter ou trocar
      (consultório, estúdio de tatuagem, clínica de estética, etc.)?
- [ ] **Interface**: janela desktop nativa (PySide6) ou visual web dentro do app?
- [ ] Alguma tela que falta (ex.: comissão de profissionais, estoque de produtos, PDV)?

Respondendo esses pontos, já começo a implementação na ordem:
**banco → regras de agenda → telas → integrações → `.exe`**.
