"""
Seed: Ambiente de demonstracao (investidor)

Cria, de forma idempotente, um tenant isolado e completo para apresentacao:

  - Empresa "Smart Audit — Demo"
  - Usuario OWNER com senha descartavel (credenciais impressas ao final)
  - Cliente "Transportadora Modelo Ltda"
  - Tipo de ativo "Veiculo" + 1 ativo raiz vinculado ao cliente
  - Formulario "Inspecao Veicular" (8 secoes, ~45 campos) publicado
  - 1 inspecao FINALIZADA com laudo: respostas, conformidades e score (~89,87 -> Aprovado)

Reexecutar o script nao duplica nada: cada entidade e reaproveitada se ja existir.
A senha do usuario demo e sempre reescrita para o valor informado, garantindo que as
credenciais impressas funcionem.

NAO use a sua conta pessoal para isto — este script existe justamente para nao expor
dados reais. Use apenas neste proposito de demonstracao.

Uso:
    python backend/scripts/seed_demo.py
    python backend/scripts/seed_demo.py --email demo@smartaudit.app --password "Demo@2026"
    python backend/scripts/seed_demo.py --company-slug smart-audit-demo
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models.asset_types import AssetType
from app.db.models.assets import Asset
from app.db.models.clients import Client
from app.db.models.companies import Company
from app.db.models.form_fields import FormField
from app.db.models.form_versions import FormVersion
from app.db.models.forms import Form
from app.db.models.memberships import Membership
from app.db.models.submission_conformities import SubmissionConformity
from app.db.models.submission_values import SubmissionValue
from app.db.models.submissions import Submission
from app.db.models.users import User

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

COMPANY_NAME = "Smart Audit — Demo"
COMPANY_SLUG = "smart-audit-demo"
DEFAULT_EMAIL = "demo@smartaudit.app"
DEFAULT_PASSWORD = "Demo@2026"
USER_NAME = "Convidado Demo"

CLIENT_NAME = "Transportadora Modelo Ltda"
ASSET_TYPE_NAME = "Veiculo"
ASSET_IDENTIFIER = "Caminhao Volvo FH 540 — ABC-1D23"

FORM_NAME = "Inspecao Veicular"
FORM_DESC = (
    "Formulario completo de inspecao veicular por secoes: identificacao, carroceria, "
    "motor, interior e documentacao."
)

# ---------------------------------------------------------------------------
# Definicao do formulario (mesma estrutura do seed_inspecao_veicular)
# ---------------------------------------------------------------------------

FIELDS: list[dict] = [
    {"type": "section",  "label": "Identificacao"},
    {"key": "placa",        "label": "Placa do veiculo",       "field_type": "text",    "required": True},
    {"key": "modelo",       "label": "Modelo / Marca",         "field_type": "text",    "required": True},
    {"key": "ano",          "label": "Ano de fabricacao",      "field_type": "number",  "required": True},
    {"key": "km",           "label": "Quilometragem atual",    "field_type": "number",  "required": True},
    {"key": "inspetor",     "label": "Nome do inspetor",       "field_type": "text",    "required": True},
    {"key": "data_insp",    "label": "Data da inspecao",       "field_type": "date",    "required": True},

    {"type": "section",  "label": "Dianteira"},
    {"key": "di_parachoque",  "label": "Para-choque dianteiro integro",        "field_type": "boolean", "weight": 2},
    {"key": "di_farol_baixo", "label": "Farois baixos funcionando",            "field_type": "boolean", "required": True, "weight": 3},
    {"key": "di_farol_alto",  "label": "Farois altos funcionando",             "field_type": "boolean", "required": True, "weight": 2},
    {"key": "di_setas",       "label": "Setas dianteiras funcionando",         "field_type": "boolean", "required": True, "weight": 2},
    {"key": "di_limpador",    "label": "Limpadores de para-brisa funcionando", "field_type": "boolean", "required": True, "weight": 2},
    {"key": "di_parabrisa",   "label": "Para-brisa sem trincas ou rachaduras", "field_type": "boolean", "required": True, "weight": 3},

    {"type": "section",  "label": "Lateral Esquerda"},
    {"key": "le_retrovisor",  "label": "Espelho retrovisor esquerdo integro",          "field_type": "boolean", "required": True, "weight": 2},
    {"key": "le_pneu_diant",  "label": "Pneu dianteiro esquerdo em boas condicoes",    "field_type": "boolean", "required": True, "weight": 3},
    {"key": "le_pneu_tras",   "label": "Pneu traseiro esquerdo em boas condicoes",     "field_type": "boolean", "required": True, "weight": 3},
    {"key": "le_lataria",     "label": "Lataria esquerda sem avarias significativas",  "field_type": "boolean", "weight": 1, "allow_na": True},

    {"type": "section",  "label": "Lateral Direita"},
    {"key": "ld_retrovisor",  "label": "Espelho retrovisor direito integro",           "field_type": "boolean", "required": True, "weight": 2},
    {"key": "ld_pneu_diant",  "label": "Pneu dianteiro direito em boas condicoes",     "field_type": "boolean", "required": True, "weight": 3},
    {"key": "ld_pneu_tras",   "label": "Pneu traseiro direito em boas condicoes",      "field_type": "boolean", "required": True, "weight": 3},
    {"key": "ld_lataria",     "label": "Lataria direita sem avarias significativas",   "field_type": "boolean", "weight": 1, "allow_na": True},

    {"type": "section",  "label": "Traseira"},
    {"key": "tr_parachoque",  "label": "Para-choque traseiro integro",       "field_type": "boolean", "weight": 2},
    {"key": "tr_lanterna",    "label": "Lanternas traseiras funcionando",    "field_type": "boolean", "required": True, "weight": 3},
    {"key": "tr_luz_freio",   "label": "Luz de freio funcionando",           "field_type": "boolean", "required": True, "weight": 3},
    {"key": "tr_luz_re",      "label": "Luz de re funcionando",              "field_type": "boolean", "required": True, "weight": 2},
    {"key": "tr_setas",       "label": "Setas traseiras funcionando",        "field_type": "boolean", "required": True, "weight": 2},

    {"type": "section",  "label": "Motor"},
    {"key": "mo_oleo",        "label": "Nivel de oleo adequado",          "field_type": "boolean", "required": True, "weight": 3},
    {"key": "mo_agua",        "label": "Nivel de arrefecimento adequado", "field_type": "boolean", "required": True, "weight": 2},
    {"key": "mo_correia",     "label": "Correia dentada em bom estado",   "field_type": "boolean", "required": True, "weight": 3},
    {"key": "mo_vazamento",   "label": "Sem vazamentos visiveis",         "field_type": "boolean", "required": True, "weight": 3},
    {"key": "mo_bateria",     "label": "Bateria em bom estado",           "field_type": "boolean", "required": True, "weight": 2},

    {"type": "section",  "label": "Interior"},
    {"key": "in_cinto_mot",   "label": "Cinto de seguranca do motorista funcionando",      "field_type": "boolean", "required": True, "weight": 3},
    {"key": "in_cinto_pass",  "label": "Cintos dos passageiros funcionando",               "field_type": "boolean", "required": True, "weight": 2},
    {"key": "in_freio_mao",   "label": "Freio de mao funcionando",                         "field_type": "boolean", "required": True, "weight": 3},
    {"key": "in_airbag",      "label": "Airbag sem luz de aviso no painel",                "field_type": "boolean", "required": True, "weight": 3},
    {"key": "in_ac",          "label": "Ar-condicionado funcionando",                      "field_type": "boolean", "weight": 1, "allow_na": True},
    {"key": "in_extintor",    "label": "Extintor de incendio presente e dentro validade", "field_type": "boolean", "required": True, "weight": 3},
    {"key": "in_triangulo",   "label": "Triangulo de sinalizacao presente",               "field_type": "boolean", "required": True, "weight": 2},
    {"key": "in_estepe",      "label": "Estepe em boas condicoes",                         "field_type": "boolean", "required": True, "weight": 2},
    {"key": "in_macaco",      "label": "Macaco e chave de roda presentes",                 "field_type": "boolean", "required": True, "weight": 1},

    {"type": "section",  "label": "Documentacao"},
    {"key": "do_crlv",        "label": "CRLV (licenciamento) em dia", "field_type": "boolean", "required": True, "weight": 3},
    {"key": "do_seguro",      "label": "Seguro obrigatorio em dia",   "field_type": "boolean", "required": True, "weight": 2},
    {"key": "do_tacografo",   "label": "Tacografo aferido",           "field_type": "boolean", "weight": 3, "allow_na": True},
    {"key": "do_obs",         "label": "Observacoes gerais",          "field_type": "text"},
]

# ---------------------------------------------------------------------------
# Roteiro da inspecao demo (respostas + conformidades)
# ---------------------------------------------------------------------------

# Campos booleanos marcados como NAO CONFORME (com justificativa realista).
NAO_CONFORME: dict[str, str] = {
    "di_parabrisa": "Trinca de ~15 cm no canto inferior direito do para-brisa.",
    "le_pneu_tras": "Desgaste irregular na banda; profundidade abaixo do limite legal (1,6 mm).",
    "tr_luz_re": "Lampada da luz de re queimada.",
}

# Campos booleanos respondidos como N/A (nao entram no score).
NA_FIELDS: set[str] = {"le_lataria", "ld_lataria", "in_ac", "do_tacografo"}

# Respostas dos campos nao-booleanos (identificacao + observacoes).
DATA_INSP = date(2026, 8, 15)
VALUES: dict[str, object] = {
    "placa": "ABC-1D23",
    "modelo": "Volvo FH 540",
    "ano": 2021,
    "km": 487200,
    "inspetor": "Carlos Andrade",
    "data_insp": DATA_INSP,
    "do_obs": (
        "Veiculo em boas condicoes gerais. As nao conformidades registradas "
        "(para-brisa, pneu traseiro esquerdo e luz de re) devem ser corrigidas "
        "antes da liberacao para operacao."
    ),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_config(item: dict) -> dict:
    cfg: dict = {}
    if item.get("weight"):
        cfg["weight"] = float(item["weight"])
    if item.get("allow_na"):
        cfg["allow_na"] = True
    return cfg


async def _get_or_create_user(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            name=USER_NAME,
            email=email,
            password_hash=hash_password(password),
            is_active=True,
        )
        db.add(user)
        await db.flush()
        print(f"  + usuario criado: {email}")
    else:
        # Garante que as credenciais impressas funcionem (conta de demo).
        user.password_hash = hash_password(password)
        print(f"  = usuario reaproveitado (senha redefinida): {email}")
    return user


async def _get_or_create_company(db: AsyncSession, slug: str) -> Company:
    company = await db.scalar(select(Company).where(Company.slug == slug))
    if company is None:
        company = Company(
            name=COMPANY_NAME,
            slug=slug,
            plan="pro",
            is_active=True,
            contact_email="contato@smartaudit.app",
        )
        db.add(company)
        await db.flush()
        print(f"  + empresa criada: {COMPANY_NAME} ({slug})")
    else:
        print(f"  = empresa reaproveitada: {company.name} ({slug})")
    return company


async def _ensure_membership(db: AsyncSession, company: Company, user: User) -> None:
    membership = await db.scalar(
        select(Membership).where(
            Membership.company_id == company.id, Membership.user_id == user.id
        )
    )
    if membership is None:
        db.add(Membership(company_id=company.id, user_id=user.id, role="OWNER"))
        await db.flush()
        print("  + membership OWNER criado")
    else:
        print("  = membership ja existente")


async def _get_or_create_client(db: AsyncSession, company: Company) -> Client:
    client = await db.scalar(
        select(Client).where(Client.company_id == company.id, Client.name == CLIENT_NAME)
    )
    if client is None:
        client = Client(company_id=str(company.id), name=CLIENT_NAME, is_active=True)
        db.add(client)
        await db.flush()
        print(f"  + cliente criado: {CLIENT_NAME}")
    else:
        print(f"  = cliente reaproveitado: {CLIENT_NAME}")
    return client


async def _get_or_create_asset_type(db: AsyncSession, company: Company) -> AssetType:
    asset_type = await db.scalar(
        select(AssetType).where(
            AssetType.company_id == company.id, AssetType.name == ASSET_TYPE_NAME
        )
    )
    if asset_type is None:
        asset_type = AssetType(
            company_id=str(company.id),
            name=ASSET_TYPE_NAME,
            description="Veiculos rodoviarios de carga e passageiros.",
            attributes_schema={
                "placa": {"type": "string", "required": True},
                "ano": {"type": "number", "required": False},
            },
            is_active=True,
        )
        db.add(asset_type)
        await db.flush()
        print(f"  + tipo de ativo criado: {ASSET_TYPE_NAME}")
    else:
        print(f"  = tipo de ativo reaproveitado: {ASSET_TYPE_NAME}")
    return asset_type


async def _get_or_create_asset(
    db: AsyncSession, company: Company, asset_type: AssetType, client: Client
) -> Asset:
    asset = await db.scalar(
        select(Asset).where(
            Asset.company_id == company.id, Asset.identifier == ASSET_IDENTIFIER
        )
    )
    if asset is None:
        asset = Asset(
            company_id=str(company.id),
            asset_type_id=str(asset_type.id),
            parent_asset_id=None,
            client_id=str(client.id),
            identifier=ASSET_IDENTIFIER,
            attributes_json={"placa": "ABC-1D23", "ano": 2021},
            status="active",
        )
        db.add(asset)
        await db.flush()
        print(f"  + ativo criado: {ASSET_IDENTIFIER}")
    else:
        print(f"  = ativo reaproveitado: {ASSET_IDENTIFIER}")
    return asset


async def _get_or_create_form(
    db: AsyncSession, company: Company, user: User
) -> tuple[Form, FormVersion, list[FormField]]:
    form = await db.scalar(
        select(Form).where(Form.company_id == company.id, Form.name == FORM_NAME)
    )
    if form is not None:
        version = await db.scalar(
            select(FormVersion)
            .where(FormVersion.form_id == form.id)
            .order_by(FormVersion.version.desc())
        )
        fields = list(
            await db.scalars(
                select(FormField)
                .where(FormField.form_version_id == version.id)
                .order_by(FormField.position)
            )
        )
        print(f"  = formulario reaproveitado: {FORM_NAME} (v{version.version})")
        return form, version, fields

    form = Form(
        company_id=str(company.id),
        name=FORM_NAME,
        description=FORM_DESC,
        is_active=True,
        created_by=str(user.id),
    )
    db.add(form)
    await db.flush()

    version = FormVersion(
        form_id=str(form.id),
        version=1,
        status="published",
        published_at=datetime.now(UTC),
        created_by=str(user.id),
    )
    db.add(version)
    await db.flush()

    fields: list[FormField] = []
    position = 0
    for item in FIELDS:
        position += 1
        if item.get("type") == "section":
            field = FormField(
                form_version_id=str(version.id),
                key=f"__section_{position}__",
                label=item["label"],
                field_type="section",
                required=False,
                position=position,
                config_json={},
            )
        else:
            field = FormField(
                form_version_id=str(version.id),
                key=item["key"],
                label=item["label"],
                field_type=item["field_type"],
                required=item.get("required", False),
                position=position,
                config_json=_build_config(item),
            )
        db.add(field)
        fields.append(field)

    await db.flush()
    print(f"  + formulario criado: {FORM_NAME} (v1, {position} posicoes)")
    return form, version, fields


def _serialize(value: object) -> object:
    return value.isoformat() if isinstance(value, date) else value


async def _create_completed_submission(
    db: AsyncSession,
    company: Company,
    user: User,
    version: FormVersion,
    fields: list[FormField],
    asset: Asset,
) -> Submission | None:
    existing = await db.scalar(
        select(Submission).where(
            Submission.company_id == company.id,
            Submission.asset_id == asset.id,
            Submission.status == "completed",
        )
    )
    if existing is not None:
        print(f"  = inspecao finalizada ja existe (id={existing.id}). Nada a fazer.")
        return existing

    finished_at = datetime.now(UTC)
    submission = Submission(
        company_id=str(company.id),
        form_version_id=str(version.id),
        created_by=str(user.id),
        asset_id=str(asset.id),
        status="completed",
        started_at=finished_at - timedelta(minutes=25),
        finished_at=finished_at,
        answers_json={},
    )
    db.add(submission)
    await db.flush()

    answers: dict[str, object] = {}
    conformities: list[SubmissionConformity] = []

    for field in fields:
        if field.field_type == "section":
            continue

        value = SubmissionValue(
            submission_id=str(submission.id),
            form_field_id=str(field.id),
            asset_id=None,
        )

        if field.field_type == "boolean":
            if field.key in NA_FIELDS:
                value.value_text = "na"
                answers[field.key] = "na"
                # N/A nao gera conformidade — fica fora do score.
            else:
                status_value = "nao_conforme" if field.key in NAO_CONFORME else "conforme"
                is_conforme = status_value == "conforme"
                value.value_boolean = is_conforme
                answers[field.key] = is_conforme
                conformities.append(
                    SubmissionConformity(
                        submission_id=str(submission.id),
                        form_field_id=str(field.id),
                        asset_id=None,
                        status=status_value,
                        justification=NAO_CONFORME.get(field.key),
                    )
                )
        elif field.field_type == "number":
            raw = VALUES[field.key]
            value.value_number = float(raw)  # type: ignore[arg-type]
            answers[field.key] = _serialize(raw)
        elif field.field_type == "date":
            value.value_date = VALUES[field.key]  # type: ignore[assignment]
            answers[field.key] = _serialize(VALUES[field.key])
        else:  # text
            raw = VALUES.get(field.key)
            value.value_text = raw  # type: ignore[assignment]
            answers[field.key] = _serialize(raw)

        db.add(value)

    for conformity in conformities:
        db.add(conformity)

    submission.answers_json = answers

    # Score ponderado (ADR-0008): soma de peso dos conformes / soma de peso dos avaliados.
    fields_by_id = {str(f.id): f for f in fields}
    weighted_total = 0.0
    weighted_conformes = 0.0
    for conformity in conformities:
        field = fields_by_id[str(conformity.form_field_id)]
        weight = float((field.config_json or {}).get("weight") or 1.0)
        weighted_total += weight
        if conformity.status == "conforme":
            weighted_conformes += weight
    submission.score = round((weighted_conformes / weighted_total) * 100, 2)

    await db.flush()
    print(
        f"  + inspecao finalizada criada: score={submission.score} "
        f"({len(conformities)} avaliacoes, {len(NAO_CONFORME)} nao conformes, "
        f"{len(NA_FIELDS)} N/A)"
    )
    return submission


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

async def run(email: str, password: str, slug: str) -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)

    async with AsyncSession(engine, expire_on_commit=False) as db:
        print("Semeando ambiente de demonstracao...\n")
        user = await _get_or_create_user(db, email, password)
        company = await _get_or_create_company(db, slug)
        await _ensure_membership(db, company, user)
        client = await _get_or_create_client(db, company)
        asset_type = await _get_or_create_asset_type(db, company)
        asset = await _get_or_create_asset(db, company, asset_type, client)
        _, version, fields = await _get_or_create_form(db, company, user)
        submission = await _create_completed_submission(
            db, company, user, version, fields, asset
        )

        await db.commit()

    await engine.dispose()

    print("\n" + "=" * 58)
    print("  AMBIENTE DE DEMONSTRACAO PRONTO")
    print("=" * 58)
    print(f"  Login   : {email}")
    print(f"  Senha   : {password}")
    print(f"  Empresa : {COMPANY_NAME}")
    print("  Roteiro sugerido para o convidado:")
    print("    1. Entrar e abrir o Dashboard")
    print(f"    2. Clientes -> {CLIENT_NAME} -> arvore de ativos")
    print("    3. Inspecoes -> abrir a inspecao finalizada -> ver o laudo/score")
    if submission is not None and submission.score is not None:
        print(f"       (score do laudo: {submission.score} — Aprovado)")
    print("=" * 58)
    print("  Conta de demonstracao isolada — nao contem dados reais.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed: ambiente de demonstracao (investidor)")
    parser.add_argument("--email", default=DEFAULT_EMAIL, help=f"E-mail do login demo (padrao: {DEFAULT_EMAIL})")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Senha do login demo")
    parser.add_argument("--company-slug", default=COMPANY_SLUG, help=f"Slug da empresa demo (padrao: {COMPANY_SLUG})")
    args = parser.parse_args()
    asyncio.run(run(args.email, args.password, args.company_slug))
