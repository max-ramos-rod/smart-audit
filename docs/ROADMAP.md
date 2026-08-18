# Roadmap — Smart Audit

> **Papel deste documento:** visão executiva e navegável do produto — o que **já está pronto**,
> o que vem **a seguir** e em que **ordem/dependência**. Consolida a estratégia do
> [`Design_Record_Evolutivo.md`](Design_Record_Evolutivo.md) com o estado **verificado no código**.
> A numeração dos horizontes reflete **dependência e prioridade**, não cronograma fixo.
>
> **Status:** vivo · **Última revisão:** 2026-08-18 · **Fonte da verdade do "pronto":** ADRs com
> status `Aceita`, migrations Alembic e o código em `backend/app/` / `frontend/src/`.

**Legenda:** ✅ entregue · 🔜 próximo · 🧭 planejado · 💤 sob demanda (só quando um contrato exigir)

---

## 0. Onde estamos (tese em uma frase)

O Smart Audit é hoje um **motor de inspeção/auditoria multiempresa completo e em produção**. O
roadmap o transforma em uma **plataforma de conformidade de ativos** com um diferencial
defensável: **geração de checklist por IA**. A sequência é deliberada — primeiro tornar o produto
**cobrável com responsabilidade**, depois cravar o **diferencial**, depois abrir o **mercado
regulado** (onde está o orçamento).

---

## 1. ✅ Já entregue (base sólida, em produção)

Fundação madura, testada (~300 testes backend + ~185 frontend) e rodando em
`smartaudit.goevolux.com.br`.

| Capacidade | Estado | Referência |
|---|---|---|
| Multiempresa (tenant por `memberships`, `X-Company-Id`) | ✅ | ADR-0003 |
| RBAC por papéis (OWNER/ADMIN/MANAGER/INSPECTOR/VIEWER) | ✅ | ADR-0004 |
| Formulários versionados imutáveis | ✅ | ADR-0005 |
| Modelo híbrido de respostas (relacional + snapshot) | ✅ | ADR-0006 |
| Score ponderado por conformidade (0–100) | ✅ | ADR-0008 |
| Evidências unificadas por escopo (foto/vídeo/áudio/PDF) | ✅ | ADR-0017 |
| **Ativos genéricos** (árvore, tipos, clientes) — DR-0001 Fase 1 | ✅ | ADR-0015 |
| Vínculo inspeção→ativo | ✅ | DR-0002 Fase 1 |
| **Inspeção por componente** (expande campo por componente) — DR-0002 Fases 2–3 | ✅ | ADR-0016 |
| Exportação de laudo em PDF + CSV | ✅ | — |
| Convite de usuário, reset de senha, e-mail fail-soft | ✅ | ADR-0013/0014 |
| Auditoria, notificações derivadas, busca | ✅ | ADR-0010 |

> **Destaque de venda:** a inspeção por componente (um caminhão com 4 rodas vira 4 avaliações
> independentes, sem o inspetor pular nenhuma) é um diferencial técnico já **demonstrável**.

---

## 2. 🔜 Horizonte 1 — Fundação comercial ("Vendável")

**Objetivo:** poder cobrar do primeiro cliente sem gambiarra operacional. É o desbloqueador de
receita — não adiciona features "sexy", mas remove o que impede um contrato.

| Entrega | Por que importa | Esforço* |
|---|---|---|
| **Storage externo (S3/R2)** para uploads | Hoje os arquivos ficam em disco local — não sobrevivem a redeploy/múltiplos nós. É o maior risco operacional (perda de evidência). | M |
| **Onboarding de empresa sem SSH** | Hoje o 1º OWNER de uma empresa nova é criado por script manual. Precisa de um bootstrap self-service (ou painel de plataforma). | M |
| **E-mail transacional** (domínio autenticado SPF/DKIM) | Convites/laudos caindo em spam matam a adoção. | S |
| **Cobrança manual + 1–2 clientes de referência** | Provar tração antes de automatizar billing. | S |

**Dependências:** nenhuma técnica bloqueante — pode começar já. **Risco:** baixo/médio (o
storage externo é o item mais sensível).

---

## 3. 🔜 Horizonte 2 — Diferencial: Geração de checklist por IA (MVP)

**Objetivo:** o cliente sobe uma **norma/contrato/procedimento** e a IA devolve um **rascunho de
formulário** pronto para revisar. Ataca a maior fricção de adoção do mercado (montar checklist do
zero) e é a base do **moat**.

| Entrega | Por que importa | Esforço* |
|---|---|---|
| Pipeline **assíncrono** (fila → OCR/extração → chunking → LLM → rascunho) | Custo controlado, sem travar o request. | L |
| **Dedup por hash** de documento | Nunca reprocessar o mesmo documento — corta custo. | S |
| **Human-in-the-loop obrigatório** (rascunho cai no composer atual; publica só por ação humana) | Qualidade e responsabilidade; respeita o versionamento imutável (ADR-0005). | S |
| Começo da **biblioteca proprietária de checklists de normas** | Ativo defensável de longo prazo (o moat real, não a feature em si). | contínuo |

**Dependências:** independente do core; usa o composer de formulários já existente como tela de
revisão. **Risco:** médio — qualidade do rascunho e custo de IA (mitigados por async + dedup +
prompt caching). **Referência:** DR-0003.

---

## 4. 🧭 Horizonte 3 — Score regulado + Relatório pluggável

**Objetivo:** destravar o **vertical regulado** (ISO/NBR/OSHA/FDA), onde está o orçamento.

| Entrega | Por que importa | Esforço* |
|---|---|---|
| **Item crítico / knockout** | Um item crítico reprovado reprova o laudo, independentemente do score numérico. Requisito de norma. | M |
| **Threshold de aprovação configurável** por formulário | Cada norma tem seu corte de aprovação. | S |
| **Abstração `ReportRenderer`** (PDF vira um renderer entre vários) | Abre Excel/JSON/webhook/API sem reescrever o serviço de inspeção. Reusa o padrão do `EmailSender`. | M |

**Dependências:** estende o ADR-0008 (score) sem quebrá-lo; o peso continua válido.
**Risco:** médio. **Referência:** DR-0004, DR-0006.

---

## 5. 🧭 Horizonte 4 — Ciclo de conformidade (fecha o loop)

**Objetivo:** hoje o produto **detecta** problemas, mas o ciclo morre no relatório. Aqui ele fecha.

| Entrega | Por que importa | Esforço* |
|---|---|---|
| **Ações corretivas** (responsável, prazo, status, evidência de resolução) vinculadas a itens não conformes | Transforma inspeção em gestão de conformidade. | M |
| **Re-inspeção** (nova submission ligada à origem; item só "fecha" após reavaliação) | Rastreabilidade do que foi corrigido. | M |
| **Laudo/certificado formal** (aprovado/reprovado + validade) via `ReportRenderer` | O entregável que o cliente regulado precisa emitir. | M |

**Dependências:** o laudo formal usa o `ReportRenderer` do Horizonte 3. **Referência:** DR-0005.

---

## 6. 💤 Horizonte 5 — Maturidade internacional / enterprise (sob demanda)

Só entra quando um **contrato específico exigir** — projetado para ser aditivo, sem reescrever o core.

- Residência de dados / multi-região (region-pinning por tenant)
- Assinatura eletrônica + trilha imutável (ICP-Brasil / 21 CFR Part 11 / eIDAS)
- i18n de conteúdo (labels traduzíveis) e locale completo
- Offline-first / PWA para inspeção de campo sem conectividade
- RBAC dinâmico (papéis customizáveis por empresa)
- Integrações enterprise (API pública, webhooks, conectores ERP/CMMS)
- Portal do cliente externo (login para ver/baixar seus laudos)
- Billing self-service (planos, cobrança automática)

**Referência:** Design_Record_Evolutivo §15.

---

## 7. Itens menores e dívida técnica (encaixáveis entre horizontes)

| Item | Origem | Gatilho |
|---|---|---|
| **Blueprint de composição** (`asset_type_components`) + expansão automática ao criar ativo | DR-0001 Fase 2 | quando o cadastro manual de componentes virar fricção |
| **Seção repetível inteira** (grupo de campos por componente, não só campo isolado) | DR-0002 Q4 | quando surgir demanda de agrupar vários campos por componente |
| **Limpeza física de arquivos órfãos** após exclusão de evidências | [TECH_BACKLOG](TECH_BACKLOG.md) TB-001 | ao introduzir hard-delete de inspeção, ou por reconciliação periódica |
| Validação de `attributes_schema` no service | DR-0001 M1 | quando a integridade de atributos de ativo importar |

---

## 8. Visão sequencial (dependência, não calendário)

```
✅ BASE (em produção)
   multiempresa · forms versionados · respostas híbridas · score · evidências
   · ativos/clientes · INSPEÇÃO POR COMPONENTE
        │
        ▼
🔜 H1 — Vendável ......... storage externo · onboarding sem SSH · e-mail transacional
        │                  → desbloqueia cobrar
        ▼
🔜 H2 — IA (diferencial) . upload de norma → rascunho de checklist (async, human-in-loop)
        │                  → acelera vendas + começa o moat
        ▼
🧭 H3 — Regulado ......... item crítico · threshold · ReportRenderer
        │                  → abre o vertical com orçamento
        ▼
🧭 H4 — Ciclo conform. ... ações corretivas · re-inspeção · laudo formal
        │
        ▼
💤 H5 — Internacional .... residência de dados · e-signature · i18n · offline (sob demanda)
```

\* **Esforço** é uma estimativa grosseira relativa (S/M/L), não um prazo. A prioridade real é
orientada a **receita e contrato** — cada horizonte é destravado por demanda concreta.
